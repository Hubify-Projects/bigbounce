"""Conditional parity-even evaluation with ACT DR6 Lite and complementary Planck."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

from act_dr6_cmbonly import ACTDR6CMBonly, PlanckActCut
import camb
from scipy.optimize import minimize, minimize_scalar
from cobaya.likelihoods.planck_2018_lowl.TT import TT
import numpy as np

from coupled_rotation import flat_settings
from solve import H0

COLUMN = {"tt":0,"te":3,"ee":1}
CAL_BOUNDS = [(0.97,1.03),(0.9,1.1)]


class ConditionalLikelihood:
    def __init__(self, packages):
        self.components = {
            "act_dr6_lite":ACTDR6CMBonly(packages_path=packages),
            "planck_cut_plik_lite":PlanckActCut(
                {"dataset_params":{"use_cl":"tt te ee","lmin_cuts":"0 0 0","lmax_cuts":"1000 600 600"}},
                packages_path=packages),
            "planck_low_tt":TT(packages_path=packages),
        }
        meta = self.components["act_dr6_lite"].spec_meta
        self.support = max(int(m["window"].values[np.any(m["window"].weight!=0,axis=1)].max())
                           for m in meta)
        self.pad_to = 1+max(int(m["window"].values.max()) for m in meta)
        assert self.support == 6325 and self.pad_to == 8502
        for like in self.components.values():
            like.provider = self

    def get_Cl(self, ell_factor=False, units="FIRASmuK2"):
        assert ell_factor and units == "FIRASmuK2"
        return self.spectra

    def profile_calibrations(self, matrix):
        assert len(matrix)>self.support and np.isfinite(matrix).all()
        self.spectra = {"ell":np.arange(max(len(matrix),self.pad_to))}
        padding = max(0,self.pad_to-len(matrix))
        for name,col in COLUMN.items():
            self.spectra[name] = np.pad(matrix[:,col],(0,padding))
        def components(cal):
            a,p = cal
            scores = {key:float(-2*like.logp(A_act=a,P_act=p,A_planck=a))
                      for key,like in self.components.items()}
            scores["dipole_calibration_prior"] = ((a-1)/.003)**2
            return scores
        fit = minimize(lambda cal:sum(components(cal).values()), [1.,1.], bounds=CAL_BOUNDS,
                       method="L-BFGS-B", options={"ftol":1e-12})
        if not fit.success or not np.isfinite(fit.fun):
            raise RuntimeError("Calibration profile failed")
        return {"score":float(fit.fun),"a_act_planck":float(fit.x[0]),"p_act":float(fit.x[1]),
                "components":components(fit.x)}


def unrotated_spectra(hubble,theta,mass,lmax):
    p,_ = flat_settings(theta,mass,hubble,lmax,1.)
    result = camb.get_results(p)
    assert abs(result.hubble_parameter(0.)-hubble)<1e-6
    return result.get_birefringence_cls(lmax,CMB_unit="muK",lensed=True)


def hubble_profile(job,packages,lmax):
    draw,theta,mass = job
    likelihood = ConditionalLikelihood(packages)
    def score(hubble,limit):
        return likelihood.profile_calibrations(unrotated_spectra(hubble,theta,mass,limit))
    fit = minimize_scalar(lambda h:score(h,lmax)["score"],bounds=(63.,72.),method="bounded",
                          options={"xatol":.015})
    if not fit.success or not 63.1<fit.x<71.9:
        raise RuntimeError("Hubble profile failed or hit the scan boundary")
    refined = minimize_scalar(lambda h:score(h,8050)["score"],
                              bounds=(fit.x-.08,fit.x+.08),method="bounded",options={"xatol":.002})
    if not refined.success or abs(refined.x-fit.x)>.07:
        raise RuntimeError("High-lmax Hubble profile failed to reproduce the bracket")
    return {"draw_id":draw,"h_at_minimum":float(refined.x),"h_profile":score(float(refined.x),8050),
            "h_fixed":score(H0,8050),"coarse_h_at_minimum":float(fit.x),
            "profile_objective_change_at_higher_lmax":float(refined.fun-fit.fun)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packages")
    p.add_argument("spectra",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--h-profile-draws",type=Path)
    args = p.parse_args()
    like = ConditionalLikelihood(args.packages)
    rows = []
    with np.load(args.spectra) as runs:
        lmax = int(runs["ell"][-1])
        standard = like.profile_calibrations(unrotated_spectra(H0,None,0.,lmax))
        for draw,(constant,evolving,zero) in zip(runs["ids"],runs["spectra"],strict=True):
            rec = {"draw_id":int(draw),**{kind:like.profile_calibrations(matrix)
                                        for kind,matrix in (("constant",constant),("evolving",evolving),("zero",zero))}}
            rows.append(rec)
    profiles = []
    if args.h_profile_draws:
        with np.load(args.h_profile_draws) as data:
            jobs = [(None,None,0.)] + [(int(d),float(t),10**float(m)) for d,t,m in
                    zip(data["ids"],data["angle"],data["log_mass"],strict=True) if d in (78555,91551)]
        solve = partial(hubble_profile,packages=args.packages,lmax=6800)
        with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context("spawn")) as pool:
            profiles = list(pool.map(solve,jobs))
    args.output.write_text(json.dumps({"scope":"ACT DR6 Lite, complementary Planck Plik Lite and low-TT, "
            "shared dipole calibration A and ACT P profiled. Parity-even likelihood only.",
            "act_window_actual_support_max":like.support,"lcdm_fixed":standard,"draws":rows,
            "unrotated_h0_profiles":profiles},indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
