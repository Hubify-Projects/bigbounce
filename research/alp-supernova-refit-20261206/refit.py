"""Profile a fixed ALP history and LCDM against CMB, BAO and one SN release at a time."""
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

from predict_supernova import SURVEYS, read_survey, sha256
from profile import CMB, CENTER, STEP, COORD, CAL_BOUNDS, bao_check, predict
from verify import native_calibration


def dovekie(root):
    path = root / "dovekie.csv"
    rows = np.array([[float(value) for value in line.split()[3:6]]
                     for line in path.read_text().splitlines() if line.startswith("SN:")])
    z, heliocentric, magnitude = rows.T
    with np.load(root / "dovekie.precision.npz") as archive:
        count = int(archive[archive.files[0]][0])
        packed = archive[archive.files[1]]
    if len(rows) != count or packed.shape != (count * (count + 1) // 2,) or np.any(z <= 0):
        raise ValueError("Unexpected data length or selection in the pinned Dovekie release")
    precision = np.zeros((count, count))
    precision[np.triu_indices(count)] = packed
    i, j = np.tril_indices(count, -1)
    precision[i, j] = precision[j, i]
    # P = L Lᵀ, so Lᵀ r whitens a precision rather than a covariance.
    triangular = cholesky(precision, lower=True).T
    return z, heliocentric, magnitude, lambda v: triangular @ v


def supernova_data(survey, original_data, new_data):
    if survey == "DES-Dovekie":
        return dovekie(new_data)
    points, magnitudes, root = read_survey(original_data, SURVEYS[survey])
    return points["zHD"], points["zHEL"], magnitudes, lambda v: solve_triangular(root, v, lower=True)


def fit(job, packages, original_data, new_data, rounds, alternate):
    survey, row, model = job
    draw = row["draw_id"]
    cmb = CMB(packages)
    bao = desi_bao_all(packages_path=packages)
    bao_z = np.unique(bao.data["z"])
    data = Path(packages)/"data/bao_data/desi_bao_dr2"
    obs = np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_mean.txt", usecols=1)
    root = cholesky(np.loadtxt(data/"desi_gaussian_bao_ALL_GCcomb_cov.txt"), lower=True)
    sn_z, helio, magnitudes, whiten = supernova_data(survey, original_data, new_data)
    z = np.union1d(bao_z, sn_z)
    ibao, isn = np.searchsorted(z, bao_z), np.searchsorted(z, sn_z)
    constant = whiten(np.ones_like(sn_z))
    basis = constant / np.linalg.norm(constant)

    def calculate(point, accuracy=1., lmax=7300):
        theory = predict(model, CENTER + STEP * point, z, accuracy, lmax)
        bao_theory = {**theory, "dm": theory["dm"][ibao], "dh": theory["dh"][ibao]}
        release = bao_check(bao, bao_theory, bao_z)
        white_bao = solve_triangular(root, np.asarray(release["predictions_in_release_order"]) - obs, lower=True)
        if abs(white_bao @ white_bao - release["score"]) > 1e-8:
            raise ValueError("Direct BAO score differs from the release likelihood")
        modulus = 25 + 5 * np.log10((1 + helio) * theory["dm"][isn])
        residual = whiten(magnitudes - modulus)
        sn = residual - basis * (basis @ residual)
        return theory["spectra"], white_bao, sn

    def evaluate(point, cal):
        spectra, white_bao, sn = calculate(point)
        cal, cmb_score = cmb.calibrate(spectra, cal)
        return (spectra, white_bao, sn), cal, np.array([cmb_score, white_bao @ white_bao, sn @ sn])

    point = (np.array([row["fit_parameters"][key] for key in COORD]) - CENTER) / STEP
    if alternate:
        point += np.array([.6, -.25, .35, .25, -.3, .3])
    prediction, cal, components = evaluate(point, row["calibrations"])
    initial = components.tolist()
    trace = []
    radius = 2.
    converged = False
    for step in range(rounds):
        epsilon = min(.5, max(.15, radius / 2))
        columns = [[], [], []]
        for unit in np.eye(len(point)):
            up, down = calculate(point + epsilon*unit), calculate(point - epsilon*unit)
            for column, a, b in zip(columns, up, down, strict=True):
                column.append((a-b)/(2*epsilon))
        spectra_grad, bao_grad, sn_grad = (np.array(column) for column in columns)

        def local(vector):
            shift = vector[:-2]
            spectra = prediction[0] + np.einsum("i,ijk->jk", shift, spectra_grad)
            b = prediction[1] + shift @ bao_grad
            s = prediction[2] + shift @ sn_grad
            return cmb.total(spectra, vector[-2:]) + b @ b + s @ s

        guess = np.r_[np.zeros(len(point)), cal]
        bounds = [(-radius, radius)]*len(point) + CAL_BOUNDS
        opt = minimize(local, guess, method="L-BFGS-B", bounds=bounds,
                       options={"ftol":1e-11, "maxiter":190})
        if not opt.success:
            opt = minimize(local, opt.x, method="Powell", bounds=bounds,
                           options={"ftol":1e-10, "xtol":1e-6, "maxiter":100})
        if not opt.success or not np.isfinite(opt.fun):
            raise RuntimeError("Response minimization failed")
        shift = opt.x[:-2]
        next_prediction, next_cal, next_score = evaluate(point + shift, opt.x[-2:])
        expected = float(components.sum() - opt.fun)
        actual = float(components.sum() - next_score.sum())
        record = {"round":step+1, "expected_improvement":expected, "measured_improvement":actual,
                  "largest_step":float(np.max(np.abs(shift))), "radius":radius,
                  "accepted":actual > 0}
        trace.append(record)
        print(survey, draw, record, flush=True)
        if actual > 0:
            point += shift
            prediction, cal, components = next_prediction, next_cal, next_score
        if expected < .008 and abs(actual) < .008 and record["largest_step"] < .15:
            converged = True
            break
        radius = min(2., radius*1.4) if actual > 0 and actual > .7 * expected else radius * .5

    evaluations = []
    for accuracy, lmax in ((1., 7300), (1.25, 8050)):
        spectra, white_bao, sn = calculate(point, accuracy, lmax)
        smooth_cal, _ = cmb.calibrate(spectra, cal)
        native = native_calibration(cmb, spectra, smooth_cal)
        evaluations.append({"accuracy":accuracy, "lmax":lmax, "CMB":native["score"],
                            "BAO":float(white_bao @ white_bao), "SN":float(sn @ sn),
                            "native_calibration":native["calibration"]})
    return {"survey":survey, "draw_id":draw, "supernova_rows":len(sn_z), "converged":converged,
            "initial_smooth_scores":initial, "final_smooth_scores":components.tolist(),
            "fit_parameters":dict(zip(COORD, CENTER + STEP*point, strict=True)),
            "evaluations":evaluations, "trace":trace}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("draws", "joint_profile", "packages", "original_data", "new_data", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--survey", nargs="+", choices=(*SURVEYS, "DES-Dovekie"), default=(*SURVEYS, "DES-Dovekie"))
    p.add_argument("--alternate-start", action="store_true")
    args = p.parse_args()
    with np.load(args.draws) as values:
        index = int(np.flatnonzero(values["ids"] == 17751).item())
        models = {None:(None, 0.), 17751:(float(values["angle"][index]), 10**float(values["log_mass"][index]))}
    rows = [row for row in json.loads(args.joint_profile.read_text())["results"] if row["draw_id"] in models]
    if len(rows) != 2 or {row["draw_id"] for row in rows} != models.keys():
        raise ValueError("Expected the joint ΛCDM and draw 17751 start points")
    jobs = [(name, row, models[row["draw_id"]]) for name in args.survey for row in rows]
    run = partial(fit, packages=str(args.packages), original_data=args.original_data,
                  new_data=args.new_data, rounds=args.rounds, alternate=args.alternate_start)
    results = {}
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=mp.get_context("spawn")) as pool:
        tasks = {pool.submit(run, job): (job[0], job[1]["draw_id"]) for job in jobs}
        for future in as_completed(tasks):
            key = tasks[future]
            results[key] = future.result()
    sources = [args.draws, args.joint_profile]
    for name in args.survey:
        if name == "DES-Dovekie":
            sources.extend(args.new_data / file for file in ("dovekie.csv", "dovekie.precision.npz"))
        else:
            sources.extend(args.original_data / file for file in SURVEYS[name][:2])
    payload = {"alternate_start":args.alternate_start,
               "input_sha256":{file.name:sha256(file) for file in sources},
               "results":[results[(name, row["draw_id"])] for name, row, _ in jobs]}
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
