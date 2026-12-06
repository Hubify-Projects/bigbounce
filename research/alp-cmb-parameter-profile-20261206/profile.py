"""Six-parameter CMB profiles for selected ALP models with a DESI DR2 BAO check."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

from cobaya.likelihoods.bao.desi_dr2.desi_bao_all import desi_bao_all
from cobaya.likelihoods.planck_2018_lowl.EE_sroll2 import EE_sroll2
import camb
import numpy as np
from scipy.optimize import brentq, minimize

from coupled_pilot import params
from even_score import ConditionalLikelihood, COLUMN, CAL_BOUNDS

CENTER = np.array([67.36,.02237,.1200,np.log(2.10055),.9649,.0544])
STEP = np.array([.35,.00025,.0025,.015,.008,.007])
COORD = ("H0","ombh2","omch2","ln_1e9_As","ns","tau")
C_KMS = 299792.458
LOW_ELL_PORT = 30


def configure(model, values, vacuum, accuracy, lmax):
    h, wb, wc, ln_as, ns, tau = values
    angle, mass = model
    p = params(angle,mass,vacuum,accuracy,lmax)
    p.set_cosmology(H0=h,ombh2=wb,omch2=wc,mnu=.06,tau=tau,omk=0.,TCMB=2.7255)
    p.InitPower.set_params(As=np.exp(ln_as)*1e-9,ns=ns)
    return p


def predict(model, values, z, accuracy, lmax):
    h = values[0]
    def residual(vacuum):
        p = configure(model,values,vacuum,accuracy,lmax)
        return camb.get_background(p,no_thermo=True).hubble_parameter(0.)/h-1.
    vacuum = 1. if model[0] is None else brentq(residual,.90,1.,xtol=1e-11)
    p = configure(model,values,vacuum,accuracy,lmax)
    result = camb.get_results(p)
    assert abs(result.hubble_parameter(0.)-h)<1e-6
    spectra = result.get_birefringence_cls(lmax,CMB_unit="muK",lensed=True)
    derived = result.get_derived_params()
    return {
        "spectra":spectra[:, [COLUMN[c] for c in ("tt","te","ee")]],
        "dm":(1+z)*result.angular_diameter_distance(z),
        "dh":C_KMS/result.hubble_parameter(z),
        "rdrag":float(derived["rdrag"]),
        "theta_star_100":float(derived["thetastar"]),
        "vacuum_fraction":vacuum,
    }


class CMB(ConditionalLikelihood):
    def __init__(self, packages):
        super().__init__(packages)
        self.sroll = EE_sroll2(packages_path=packages)
        self.sroll.provider = self

    def select(self, matrix):
        assert matrix.shape[0] > self.support and np.isfinite(matrix).all()
        padding = max(0,self.pad_to-len(matrix))
        self.spectra = {"ell":np.arange(max(len(matrix),self.pad_to)),
                        **{k:np.pad(matrix[:,j],(0,padding))
                           for j,k in enumerate(("tt","te","ee"))}}

    def terms(self, cal, interpolated):
        a,p = cal
        scores = {key:float(-2*like.logp(A_act=a,P_act=p,A_planck=a))
                  for key,like in self.components.items()}
        off = self.spectra["ee"][2:LOW_ELL_PORT]/(a*a*self.sroll._stepEE)
        if np.any(off<0.) or np.any(off>=len(self.sroll.probEE)-1):
            return {**scores,"sroll2_low_ee":np.inf,"dipole_calibration_prior":np.inf}
        if interpolated:
            floor = np.floor(off).astype(int)
            column = np.arange(len(floor))
            w = off-floor
            high,low = self.sroll.probEE[floor+1,column],self.sroll.probEE[floor,column]
            low_ee = float(-2*np.sum((1-w)*low+w*high))
        else:
            low_ee = float(-2*self.sroll.logp(A_planck=a))
        return {**scores,"sroll2_low_ee":low_ee,"dipole_calibration_prior":float(((a-1)/.003)**2)}

    def total(self, matrix, cal, interpolated=True):
        self.select(matrix)
        return sum(self.terms(cal,interpolated).values())

    def calibrate(self, matrix, start=(1.,1.)):
        self.select(matrix)
        opt = minimize(lambda a:sum(self.terms(a,True).values()),start,method="L-BFGS-B",
                       bounds=CAL_BOUNDS,options={"ftol":1e-12})
        if not opt.success:
            opt = minimize(lambda a:sum(self.terms(a,True).values()),opt.x,method="Powell",
                           bounds=CAL_BOUNDS,options={"xtol":1e-8,"ftol":1e-10})
        if not opt.success or not np.isfinite(opt.fun):
            raise RuntimeError("CMB calibration profile failed")
        return opt.x,float(opt.fun)


def bao_check(bao, background, z):
    r_drag = background["rdrag"]
    pairs = {}
    for j,value in enumerate(z):
        dm,dh = background["dm"][j],background["dh"][j]
        pairs[value] = {"DM_over_rs":dm/r_drag,"DH_over_rs":dh/r_drag,
                        "DV_over_rs":np.cbrt(value*dm**2*dh)/r_drag}
    prediction = np.array([pairs[obs.z][obs.observable] for obs in bao.data.itertuples()])
    score = float(-2*bao.logpdf(prediction))
    assert np.isfinite(score)
    return {"score":score,"predictions_in_release_order":prediction.tolist()}


def profile(job,packages,lmax,rounds,accuracy):
    draw,angle,mass,h_initial = job
    model = (angle,mass)
    cmb = CMB(packages)
    bao = desi_bao_all(packages_path=packages)
    z = np.unique(bao.data["z"])
    current = np.zeros(len(CENTER))
    current[0] = (h_initial-CENTER[0])/STEP[0]
    physical = lambda coordinate:CENTER+coordinate*STEP
    exact = lambda coordinate:predict(model,physical(coordinate),z,accuracy,lmax)
    base = exact(current)
    cal,objective = cmb.calibrate(base["spectra"])
    start_objective = objective
    trace = []
    converged = False
    radius=2.
    eps=.5
    for j in range(rounds):
        derivatives = np.array([(exact(current+eps*d)["spectra"]-exact(current-eps*d)["spectra"])/(2*eps)
                                for d in np.eye(len(CENTER))])
        def local_objective(x):
            return cmb.total(base["spectra"]+np.einsum("i,ijk->jk",x[:-2],derivatives),x[-2:])
        bounds = [(-radius,radius)]*len(CENTER)+CAL_BOUNDS
        opt = minimize(local_objective,np.r_[np.zeros(len(CENTER)),cal],method="L-BFGS-B",
                       bounds=bounds,options={"ftol":1e-10,"maxiter":175})
        if not opt.success:
            opt = minimize(local_objective,opt.x,method="Powell",bounds=bounds,
                           options={"ftol":1e-10,"xtol":1e-6,"maxiter":80})
        if not opt.success or not np.isfinite(opt.fun):
            raise RuntimeError("Local CMB response profile failed")
        displacement = opt.x[:-2]
        candidate = exact(current+displacement)
        new_cal,new_score = cmb.calibrate(candidate["spectra"],opt.x[-2:])
        predicted = objective-float(opt.fun)
        observed = objective-new_score
        trace.append({"round":j+1,"expected_reduction":predicted,"observed_reduction":observed,
                      "largest_coordinate_step":float(np.max(abs(displacement))),"trust_radius":radius})
        print(draw,trace[-1],flush=True)
        if observed>0:
            current += displacement
            base,cal,objective = candidate,new_cal,new_score
        if predicted<.03 or (abs(observed)<.02 and np.max(abs(displacement))<.18):
            converged = True
            break
        radius = min(2.,radius*1.4) if observed>.7*predicted else radius*.5
        eps = min(.5,max(.2,radius/2))

    cmb.select(base["spectra"])
    released = cmb.terms(cal,False)
    return {"draw_id":draw,"starting_score_interpolated":start_objective,
            "fit_parameters":dict(zip(COORD,physical(current),strict=True)),
            "calibration":dict(zip(("A_act_and_A_planck","P_act"),cal,strict=True)),
            "score_interpolated":objective,"score_native":sum(released.values()),
            "native_components":released,"trials":trace,"local_convergence":converged,
            "100_theta_star":base["theta_star_100"],"rdrag_mpc":base["rdrag"],
            "vacuum_fraction":base["vacuum_fraction"],"bao_dr2_at_cmb_fit":bao_check(bao,base,z)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("draws",type=Path)
    p.add_argument("hubble_profiles",type=Path)
    p.add_argument("packages")
    p.add_argument("output",type=Path)
    p.add_argument("--lmax",type=int,default=7300)
    p.add_argument("--rounds",type=int,default=4)
    p.add_argument("--accuracy",type=float,default=1.)
    p.add_argument("--draw-ids",type=int,nargs="+",default=[78555,91551])
    p.add_argument("--without-reference",action="store_true")
    args = p.parse_args()
    old = {r["draw_id"]:r["h_at_minimum"] for r in json.loads(args.hubble_profiles.read_text())["unrotated_h0_profiles"]}
    with np.load(args.draws) as d:
        jobs = ([] if args.without_reference else [(None,None,0.,old[None])]) + [(int(i),float(theta),10**float(m),old.get(int(i),66.7)) for
                i,theta,m in zip(d["ids"],d["angle"],d["log_mass"],strict=True) if i in args.draw_ids]
    assert len(jobs)==len(args.draw_ids)+int(not args.without_reference)
    solve = partial(profile,packages=args.packages,lmax=args.lmax,rounds=args.rounds,accuracy=args.accuracy)
    rows = {}
    errors = []
    with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context("spawn")) as executor:
        work = {executor.submit(solve,job):job[0] for job in jobs}
        for finished in as_completed(work):
            draw = work[finished]
            try:
                rows[draw] = finished.result()
            except Exception as error:
                print(f"Fit failed for {draw}: {error}",flush=True)
                errors.append(draw)
    if errors:
        args.output.with_suffix(".partial.json").write_text(
            json.dumps({"results":list(rows.values()),"missing_draws":errors},indent=2)+"\n")
        raise RuntimeError(f"{len(errors)} model fits failed")
    data = {"lmax":args.lmax,"accuracy":args.accuracy,"results":[rows[job[0]] for job in jobs]}
    args.output.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
