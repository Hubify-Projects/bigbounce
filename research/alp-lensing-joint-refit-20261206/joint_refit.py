"""Profile each cosmology with and without a reconstructed CMB lensing contribution."""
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

from act_dr6_lenslike import load_data
from lensing_theory import predict_joint
from predict_supernova import sha256
from refit import supernova_data
from profile import CMB, CENTER, STEP, COORD, CAL_BOUNDS, bao_check
from verify import native_calibration


def fit(job, packages, original_data, new_data, lens_path, rounds, alternate):
    survey, row, model = job
    draw = row["draw_id"]
    cmb = CMB(packages)
    bao = desi_bao_all(packages_path=packages)
    bao_z = np.unique(bao.data["z"])
    data = Path(packages)/"data/bao_data/desi_bao_dr2"
    obs = np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_mean.txt", usecols=1)
    root = cholesky(np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_cov.txt"), lower=True)
    lens = load_data("actplanck_baseline", ddir=str(lens_path), lens_only=False,
                     like_corrections=True, nsims_act=792., nsims_planck=400., trim_lmax=2998)
    lens_precision_root = cholesky(lens["cinv"], lower=True).T
    lens_observed = lens["data_binned_clkk"]
    sn_z, helio, magnitudes, whiten = supernova_data(survey, original_data, new_data)
    z = np.union1d(bao_z, sn_z)
    ibao, isn = np.searchsorted(z, bao_z), np.searchsorted(z, sn_z)
    constant = whiten(np.ones_like(sn_z))
    basis = constant / np.linalg.norm(constant)

    def calculate(point, accuracy=1., lmax=7300, lens_accuracy=4):
        theory = predict_joint(model, CENTER + STEP * point, z, accuracy, lmax, lens_accuracy, lens)
        white_lens = lens_precision_root @ (lens_observed - theory["lens_theory"])
        if abs(white_lens @ white_lens - theory["lens_score"]) > 1e-8:
            raise ValueError("Whitened reconstruction score differs from the ACT/Planck release")
        bao_theory = {**theory, "dm": theory["dm"][ibao], "dh": theory["dh"][ibao]}
        release = bao_check(bao, bao_theory, bao_z)
        white_bao = solve_triangular(root, np.asarray(release["predictions_in_release_order"]) - obs, lower=True)
        if abs(white_bao @ white_bao - release["score"]) > 1e-8:
            raise ValueError("Direct BAO score differs from the release likelihood")
        modulus = 25 + 5 * np.log10((1 + helio) * theory["dm"][isn])
        residual = whiten(magnitudes - modulus)
        sn = residual - basis * (basis @ residual)
        return theory["spectra"], white_bao, sn, white_lens

    def evaluate(point, cal):
        spectra, white_bao, sn, white_lens = calculate(point)
        cal, cmb_score = cmb.calibrate(spectra, cal)
        return (spectra, white_bao, sn, white_lens), cal, np.array([
            cmb_score, white_bao @ white_bao, sn @ sn, white_lens @ white_lens])

    initial_point = (np.array([row["fit_parameters"][key] for key in COORD]) - CENTER) / STEP
    if alternate:
        initial_point += np.array([.28, -.12, .14, .11, -.16, .14])
    point = initial_point
    prediction, cal, components = evaluate(point, row["evaluations"][-1]["native_calibration"])
    initial = components.tolist()
    fits = {}
    for use_lensing in (False, True):
        label = "with_lensing" if use_lensing else "without_lensing"
        included_terms = slice(None) if use_lensing else slice(0,3)
        if use_lensing and alternate:
            point = point + np.array([-.32,.13,-.17,-.16,.14,-.17])
            prediction,cal,components = evaluate(point,cal)
        trace = []
        radius = 1.
        converged = False
        for step in range(rounds):
            epsilon = min(.4, max(.12, radius / 2))
            columns = [[], [], [], []]
            for unit in np.eye(len(point)):
                up, down = calculate(point + epsilon*unit), calculate(point - epsilon*unit)
                for column, hi, lo in zip(columns,up,down,strict=True):
                    column.append((hi-lo)/(2*epsilon))
            spectra_grad, bao_grad, sn_grad, lens_grad = (np.array(col) for col in columns)

            def local(vector):
                shift = vector[:-2]
                spectra = prediction[0] + np.einsum("i,ijk->jk",shift,spectra_grad)
                b = prediction[1] + shift @ bao_grad
                s = prediction[2] + shift @ sn_grad
                value = cmb.total(spectra,vector[-2:]) + b @ b + s @ s
                if use_lensing:
                    ell = prediction[3] + shift @ lens_grad
                    value += ell @ ell
                return value

            guess = np.r_[np.zeros(len(point)),cal]
            bounds = [(-radius,radius)]*len(point) + CAL_BOUNDS
            opt = minimize(local,guess,method="L-BFGS-B",bounds=bounds,
                           options={"ftol":1e-11,"maxiter":150})
            if not opt.success:
                opt = minimize(local,opt.x,method="Powell",bounds=bounds,
                               options={"ftol":1e-10,"xtol":1e-6,"maxiter":90})
            if not opt.success or not np.isfinite(opt.fun):
                raise RuntimeError("Joint response minimization failed")
            shift = opt.x[:-2]
            next_prediction, next_cal, next_score = evaluate(point+shift,opt.x[-2:])
            expected = float(components[included_terms].sum()-opt.fun)
            actual = float(components[included_terms].sum()-next_score[included_terms].sum())
            record = {"round":step+1,"expected_improvement":expected,"actual_improvement":actual,
                      "largest_step":float(np.max(np.abs(shift))),"radius":radius,"accepted":actual>0}
            trace.append(record)
            print(survey,draw,label,record,flush=True)
            if actual > 0:
                point = point + shift
                prediction,cal,components = next_prediction,next_cal,next_score
            if expected < .004 and abs(actual) < .004 and record["largest_step"] < .12:
                converged = True
                break
            radius = min(1.5,radius*1.35) if actual>0 and actual>.7*expected else radius*.5

        evaluations = []
        for accuracy,lmax,lens_accuracy in ((1.,7300,4),(1.25,8050,5)):
            spectra, b, s, lens_residual = calculate(point,accuracy,lmax,lens_accuracy)
            smooth_cal,_ = cmb.calibrate(spectra,cal)
            native = native_calibration(cmb,spectra,smooth_cal)
            evaluations.append({"accuracy":accuracy,"lmax":lmax,"lens_potential_accuracy":lens_accuracy,
                                "CMB":native["score"],"BAO":float(b@b),"SN":float(s@s),
                                "lensing":float(lens_residual@lens_residual),
                                "native_calibration":native["calibration"]})
        fits[label] = {"converged":converged,"fit_parameters":dict(zip(COORD,CENTER+STEP*point,strict=True)),
                       "evaluations":evaluations,"final_smooth_scores":components.tolist(),"trace":trace}
    return {"survey":survey,"draw_id":draw,"supernova_rows":len(sn_z),"initial_scores":initial,"fits":fits}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("draws","corrected_fit","dovekie_fit","packages","corrected_data","dovekie_data","lens_data","output"):
        p.add_argument(name, type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--alternate-start", action="store_true")
    args = p.parse_args()
    with np.load(args.draws) as values:
        index = int(np.flatnonzero(values["ids"] == 17751).item())
        models = {None:(None, 0.), 17751:(float(values["angle"][index]), 10**float(values["log_mass"][index]))}
    jobs = []
    inputs = (("Pantheon+",args.corrected_fit),("DES-Dovekie",args.dovekie_fit))
    for survey,path in inputs:
        rows = [row for row in json.loads(path.read_text())["results"] if row["survey"]==survey]
        if len(rows)!=2 or {row["draw_id"] for row in rows}!=models.keys():
            raise ValueError(f"Expected both archived fits for {survey}")
        jobs.extend((survey,row,models[row["draw_id"]]) for row in rows)
    run = partial(fit,packages=str(args.packages),original_data=args.corrected_data,
                  new_data=args.dovekie_data,lens_path=args.lens_data,rounds=args.rounds,alternate=args.alternate_start)
    results = {}
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context("spawn")) as pool:
        tasks = {pool.submit(run,job):(job[0],job[1]["draw_id"]) for job in jobs}
        for future in as_completed(tasks):
            key = tasks[future]
            results[key] = future.result()
    sources = (args.draws,args.corrected_fit,args.dovekie_fit,
        args.corrected_data/"pantheon.dat",args.corrected_data/"pantheon.cov",
        args.dovekie_data/"dovekie.csv",args.dovekie_data/"dovekie.precision.npz")
    payload = {"alternate_start":args.alternate_start,"input_sha256":{f.name:sha256(f) for f in sources},
               "results":[results[(name,row["draw_id"])] for name,row,_ in jobs]}
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
