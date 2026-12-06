"""Local joint CMB and DESI DR2 BAO profiles for fixed ALP histories."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

from cobaya.likelihoods.bao.desi_dr2.desi_bao_all import desi_bao_all
import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import minimize

from profile import CMB, CENTER, STEP, COORD, CAL_BOUNDS, bao_check, predict


def fit(job, packages, lmax, accuracy, rounds):
    draw, model, start, direction = job
    cmb = CMB(packages)
    bao = desi_bao_all(packages_path=packages)
    z = np.unique(bao.data["z"])
    data = Path(packages)/"data/bao_data/desi_bao_dr2"
    observed = np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_mean.txt",usecols=1)
    cov = np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_cov.txt")
    root = cholesky(cov,lower=True)
    assert observed.shape==(13,) and root.shape==(13,13)
    values = np.array([start[k] for k in COORD])
    x = (values-CENTER)/STEP + direction

    def exact(position):
        background = predict(model,CENTER+STEP*position,z,accuracy,lmax)
        bao_release = bao_check(bao,background,z)
        theory = np.asarray(bao_release["predictions_in_release_order"])
        assert abs(bao_release["score"]-np.linalg.norm(solve_triangular(root,theory-observed,lower=True))**2)<1e-8
        return background,theory

    def split_score(point, initial_cal=(1.,1.)):
        background,theory = exact(point)
        cal, cmb_score = cmb.calibrate(background["spectra"],initial_cal)
        bao_score = float(np.linalg.norm(solve_triangular(root,theory-observed,lower=True))**2)
        return background,theory,cal,cmb_score,bao_score

    base,dist,cal,cmb_score,bao_score = split_score(x)
    initial = {"cmb_smooth":cmb_score,"bao":bao_score}
    trace = []
    radius = 2.
    eps = .5
    converged = False
    for iteration in range(rounds):
        spectra_jacobian, bao_jacobian = [], []
        for d in np.eye(len(x)):
            up,du = exact(x+eps*d)
            down,dd = exact(x-eps*d)
            spectra_jacobian.append((up["spectra"]-down["spectra"])/(2*eps))
            bao_jacobian.append((du-dd)/(2*eps))
        spectra_jacobian = np.asarray(spectra_jacobian)
        white_response = solve_triangular(root,np.asarray(bao_jacobian).T,lower=True)
        white_residual = solve_triangular(root,dist-observed,lower=True)

        def local(vector):
            shift = vector[:-2]
            cmb_model = base["spectra"]+np.einsum("i,ijk->jk",shift,spectra_jacobian)
            return cmb.total(cmb_model,vector[-2:])+np.linalg.norm(white_residual+white_response@shift)**2

        bounds = [(-radius,radius)]*len(x)+CAL_BOUNDS
        opt = minimize(local,np.r_[np.zeros(len(x)),cal],method="L-BFGS-B",
                       bounds=bounds,options={"ftol":1e-10,"maxiter":180})
        if not opt.success:
            opt = minimize(local,opt.x,method="Powell",bounds=bounds,
                           options={"ftol":1e-10,"xtol":1e-6,"maxiter":80})
        if not opt.success or not np.isfinite(opt.fun):
            raise RuntimeError("Joint response minimization failed")
        shift = opt.x[:-2]
        b_try,d_try,c_try,cmb_try,bao_try = split_score(x+shift,opt.x[-2:])
        predicted = cmb_score+bao_score-float(opt.fun)
        actual = cmb_score+bao_score-cmb_try-bao_try
        accepted = actual>0
        record = {"round":iteration+1,"predicted_improvement":predicted,"measured_improvement":actual,
                  "largest_step":float(np.max(abs(shift))),"accepted":accepted,"radius":radius,
                  "candidate_cmb":cmb_try,"candidate_bao":bao_try}
        trace.append(record)
        print(draw,record,flush=True)
        if accepted:
            x += shift
            base,dist,cal,cmb_score,bao_score = b_try,d_try,c_try,cmb_try,bao_try
        if predicted<.025 or (abs(actual)<.015 and record["largest_step"]<.12):
            converged = True
            break
        radius = min(2.,radius*1.4) if actual>.7*predicted else radius*.5
        eps = min(.5,max(.2,radius/2))

    cmb.select(base["spectra"])
    native = cmb.terms(cal,False)
    return {"draw_id":draw,"fit_parameters":dict(zip(COORD,CENTER+STEP*x,strict=True)),
            "starting_cmb_fit_score":initial,"joint_smooth_score":cmb_score+bao_score,
            "calibrations":cal.tolist(),"native_cmb_terms":native,"bao_score":bao_score,
            "distances":dist.tolist(),"rdrag_mpc":base["rdrag"],"100_theta_star":base["theta_star_100"],
            "local_convergence":converged,"trace":trace,"initial_scaled_offset":direction.tolist()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("draws",type=Path)
    p.add_argument("cmb_profile",type=Path)
    p.add_argument("packages")
    p.add_argument("output",type=Path)
    p.add_argument("--lmax",type=int,default=7300)
    p.add_argument("--accuracy",type=float,default=1.)
    p.add_argument("--rounds",type=int,default=4)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--only",type=int,nargs="+")
    p.add_argument("--alternate-start",action="store_true")
    args=p.parse_args()
    models={None:(None,0.)}
    with np.load(args.draws) as a:
        models.update({int(i):(float(t),10**float(m))
                       for i,t,m in zip(a["ids"],a["angle"],a["log_mass"],strict=True)})
    rows=json.loads(args.cmb_profile.read_text())["results"]
    if args.only:
        rows=[r for r in rows if r["draw_id"] in args.only]
        assert len(rows)==len(args.only)
    shift=np.array([.85,-.4,.5,.35,-.45,.4]) if args.alternate_start else np.zeros(len(CENTER))
    jobs=[(r["draw_id"],models[r["draw_id"]],r["fit_parameters"],shift) for r in rows]
    run=partial(fit,packages=args.packages,lmax=args.lmax,accuracy=args.accuracy,rounds=args.rounds)
    results, errors = {}, []
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context("spawn")) as pool:
        tasks={pool.submit(run,job):job[0] for job in jobs}
        for completed in as_completed(tasks):
            draw=tasks[completed]
            try:
                results[draw]=completed.result()
            except Exception as exc:
                errors.append(draw)
                print(f"Fit failed for {draw}: {exc}",flush=True)
    payload={"lmax":args.lmax,"accuracy":args.accuracy,"results":[results[j[0]] for j in jobs if j[0] in results]}
    if errors:
        args.output.with_suffix(".partial.json").write_text(json.dumps(payload,indent=2)+"\n")
        raise RuntimeError(f"Missing fits: {errors}")
    args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
