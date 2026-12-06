"""Score frozen ALP and ΛCDM fits with the released ACT DR6/Planck PR4 lensing likelihood."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import file_digest
import json
import multiprocessing as mp
from pathlib import Path

import camb
import numpy as np
from scipy.optimize import brentq

from profile import COORD, configure
from act_dr6_lenslike import generic_lnlike, load_data, pp_to_kk

TRIM_LMAX = 2998
VARIANT = "actplanck_baseline"


def read_hash(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def build_spectra(model, values, accuracy, lmax, lens_accuracy, nonlinear):
    hubble = values[0]

    def expansion_error(vacuum):
        p = configure(model, values, vacuum, accuracy, lmax)
        return camb.get_background(p, no_thermo=True).hubble_parameter(0.)/hubble - 1.

    vacuum = 1.0 if model[0] in (None, 0.) else brentq(expansion_error, .9, 1., xtol=1e-11)
    p = configure(model, values, vacuum, accuracy, lmax)
    p.set_for_lmax(lmax, lens_output_margin=1250,
                   lens_potential_accuracy=lens_accuracy, nonlinear=nonlinear)
    p.NonLinearModel.set_params(halofit_version="mead2016")
    cmb = camb.get_results(p)
    if abs(cmb.hubble_parameter(0.) - hubble) > 1e-6:
        raise ValueError("The cosmology does not reproduce the archived Hubble rate")
    pp = cmb.get_lens_potential_cls(lmax=lmax, raw_cl=True)[:,0]
    scaled_pp = cmb.get_lens_potential_cls(lmax=lmax, raw_cl=False)[:,0]
    ell = np.arange(lmax+1, dtype=float)
    kk = pp_to_kk(pp, ell)
    if not np.allclose(kk[2:], (np.pi/2)*scaled_pp[2:], rtol=2e-12, atol=0):
        raise ValueError("Raw Cphi conversion does not match the scaled CAMB convention")
    # Tcmb is fixed at 2.7255 K, so muK here matches FIRASmuK2 in Cobaya.
    tt, ee, bb, te = cmb.get_total_cls(lmax=lmax, CMB_unit="muK", raw_cl=True).T
    if not all(np.isfinite(cl).all() for cl in (kk,tt,ee,bb,te)) or min(kk[2:]) <= 0:
        raise ValueError("Invalid theoretical spectra")
    return ell, kk, tt, ee, te, bb, float(cmb.get_sigma8_0())


def score(job, settings, data):
    label, row, model = job
    result = []
    for accuracy, lmax, lens_accuracy, nonlinear in settings:
        ell, kk, tt, ee, te, bb, sigma8 = build_spectra(
            model, [row["fit_parameters"][key] for key in COORD], accuracy, lmax, lens_accuracy, nonlinear
        )
        lnlike, theory = generic_lnlike(data, ell, kk, ell, tt, ee, te, bb,
                                        trim_lmax=TRIM_LMAX, return_theory=True)
        residual = data["data_binned_clkk"] - theory
        precision = data["cinv"]
        if abs(float(residual @ precision @ residual) + 2*lnlike) > 1e-9:
            raise ValueError("Direct quadratic-form control disagrees")
        n = data["binmat_act"].shape[0]
        # Additive partition of the joint score. Off-diagonal precision
        # contributes half its cross term to each block.
        weighted = precision @ residual
        jobsplit = [float(residual[:n] @ weighted[:n]),float(residual[n:] @ weighted[n:])]
        result.append({"accuracy":accuracy,"lmax":lmax,"lens_potential_accuracy":lens_accuracy,
                       "nonlinear_mead2016":nonlinear,"chi2":float(-2*lnlike),
                       "joint_precision_attribution_act_planck":jobsplit,
                       "predicted_bandpowers":theory.tolist(),"sigma8_z0":sigma8})
        print(label,row["draw_id"],accuracy,round(-2*lnlike,6),flush=True)
    return {"training":label,"draw_id":row["draw_id"],"evaluations":result}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("draws","joint","supernova","corrected_pantheon","data","output"):
        p.add_argument(name,type=Path)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--linear",action="store_true")
    args = p.parse_args()
    with np.load(args.draws) as d:
        i = int(np.flatnonzero(d["ids"]==17751).item())
        models={None:(None,0.),17751:(float(d["angle"][i]), 10**float(d["log_mass"][i]))}
    inputs = [
        ("CMB+BAO",args.joint),("CMB+BAO+corrected Pantheon+",args.corrected_pantheon),
        ("CMB+BAO+supernova refits",args.supernova),
    ]
    jobs = []
    for label,path in inputs:
        rows = json.loads(path.read_text())["results"]
        for row in rows:
            draw = row["draw_id"]
            if draw in models:
                name = row["survey"] if path == args.supernova else label
                jobs.append((name,row,models[draw]))
    if len(jobs)!=10 or len({(name,row["draw_id"]) for name,row,_ in jobs})!=10:
        raise ValueError("Missing a matched published cosmology")
    settings = [(1.,4000,4,True),(1.25,4500,5,True)] if not args.linear else [(1.25,4500,5,False)]
    data = load_data(VARIANT, ddir=str(args.data), lens_only=False, like_corrections=True,
                     nsims_act=792., nsims_planck=400., trim_lmax=TRIM_LMAX)
    if not data["include_planck"] or data["cinv"].shape != (len(data["data_binned_clkk"]),)*2:
        raise ValueError("The official ACT+Planck joint covariance is missing")
    run = partial(score,settings=settings,data=data)
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context("spawn")) as pool:
        results = list(pool.map(run,jobs))
    sources = {label:read_hash(path) for label,path in inputs}
    sources["draws"] = read_hash(args.draws)
    payload = {"variant":VARIANT,"used_full_likelihood_corrections":True,"input_sha256":sources,
               "n_act_bins":data["binmat_act"].shape[0],"n_planck_bins":data["binmat_planck"].shape[0],
               "observed_bandpowers":data["data_binned_clkk"].tolist(),"results":results}
    args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
