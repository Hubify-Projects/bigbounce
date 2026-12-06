"""Compare time-dependent and matched constant ACT DR6 EB/TB templates."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from act_dr6_analysis.binning import BandPowers
from act_dr6_analysis.mle import MLE
from direct import design
from run import BANDS, PI_PRIOR

INDEPENDENT = "diag0.09-0.09-0.11_pa456"

def estimator_for(prior=PI_PRIOR):
    return MLE(BANDS, "abg", "EBxTB", BandPowers("baseline"),
               alpha_prior_file=prior, exclude_auto_spectra=False,
               include_off_diagonal_obs_blocks=True, ell_diagonal=False)

def root_for(estimator, params):
    covariance = estimator.cov.build_cov(params)
    if np.linalg.norm(covariance-covariance.T) > 1e-11*np.linalg.norm(covariance):
        raise ValueError("The spectral covariance is unexpectedly asymmetric")
    return cholesky((covariance+covariance.T)/2, lower=True)

def fit(white, prior_root, prior_mean, fixed_beta=None):
    target = white[:, 0]
    design_matrix = white[:, 1:]
    prior = np.zeros((5, design_matrix.shape[1]))
    prior[:, 1:6] = solve_triangular(prior_root, np.eye(5), lower=True)
    gaussian_target = solve_triangular(prior_root, prior_mean, lower=True)
    A = np.vstack((design_matrix, prior))
    y = np.r_[target, gaussian_target]
    if fixed_beta is not None:
        y = y-fixed_beta*A[:, 0]
        A = A[:, 1:]
    params, residual, rank, _ = np.linalg.lstsq(A, y, rcond=None)
    if rank != A.shape[1] or residual.size != 1:
        raise ValueError("The ACT likelihood design is rank deficient")
    if fixed_beta is not None:
        params = np.r_[fixed_beta, params]
    return params, float(residual[0])

def iterate(estimator, y, matrix, prior_root, mean, fixed_beta=None):
    params = np.zeros(estimator.Nvar)
    for iteration in range(1, 20):
        root = root_for(estimator, params)
        white = solve_triangular(root, np.column_stack((y, matrix)), lower=True)
        update, quadratic = fit(white, prior_root, mean, fixed_beta)
        if np.max(abs(update-params)) < 1e-12:
            return update, quadratic, float(2*np.log(root.diagonal()).sum()), iteration
        params = update
    raise RuntimeError("ACT covariance iteration failed to converge")

def selected_bins(estimator):
    keys = []
    for i, j in estimator.IJidx:
        bins = estimator.bandpower
        use = np.intersect1d(bins.conf[BANDS[i]]["b"], bins.conf[BANDS[j]]["b"])
        keys.extend(np.searchsorted(bins.g_b, use))
    assert len(keys) == estimator.trimSize
    return np.array(keys)

def source_matrix(matrix, template, keys, beta):
    prediction = matrix.copy()
    prediction[:, 0] = np.concatenate(template[:, keys])/beta
    return prediction

def worst(rows, mode):
    return max(rows, key=lambda row: abs(row["fits"][mode]["evolving_minus_constant"]))["draw_id"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("templates", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    nominal = estimator_for()
    nominal.load_data()
    y, matrix = design(nominal)
    nominal_prior = cholesky(nominal.alpha_prior_cov, lower=True)
    params, q0, _, it = iterate(nominal, y, matrix, nominal_prior, nominal.alpha_prior_vec)
    assert len(y)==1990 and abs(np.rad2deg(params[0])-.21507962)<1e-7
    root = root_for(nominal, params)
    keys = selected_bins(nominal)
    independent = estimator_for(INDEPENDENT)
    priors = {
        "same_array_rho_0.90": (nominal_prior, nominal.alpha_prior_vec),
        "independent": (cholesky(independent.alpha_prior_cov, lower=True), independent.alpha_prior_vec),
    }
    modes = ("free_beta", "physical_beta")
    records, witnesses = [], {}
    with np.load(args.templates) as templates:
        assert np.array_equal(templates["bin_centers"], nominal.bandpower.g_b)
        for draw, beta, mass, pair in zip(templates["ids"], templates["beta_peak_rad"],
                                          templates["log_mass"], templates["spectra_dl"]):
            matrices = [source_matrix(matrix, template, keys, beta) for template in pair]
            whites = [solve_triangular(root, np.column_stack((y, item)), lower=True) for item in matrices]
            # At the same physical beta, whitening gives the fixed-nuisance
            # distance between the two predictions in the shared covariance.
            difference = beta*(whites[1][:, 1]-whites[0][:, 1])
            record = {"draw_id": int(draw), "log10_mass_eV": float(mass),
                      "beta_peak_deg": float(np.rad2deg(beta)),
                      "covariance_weighted_fixed_nuisance_distance": float(np.linalg.norm(difference)),
                      "fits": {}}
            for name, (chol, mean) in priors.items():
                for mode in modes:
                    fixed = float(beta) if mode=="physical_beta" else None
                    (c, const), (e, evolved) = [fit(item, chol, mean, fixed) for item in whites]
                    record["fits"][name+"_"+mode] = {
                        "constant_penalized_quadratic": const,
                        "evolving_penalized_quadratic": evolved,
                        "evolving_minus_constant": evolved-const,
                        "constant_beta_deg": float(np.rad2deg(c[0])),
                        "evolving_beta_deg": float(np.rad2deg(e[0])),
                    }
            records.append(record)
            witnesses[int(draw)] = (float(beta), matrices)

    refined = {}
    for mode in modes:
        key = "same_array_rho_0.90_"+mode
        draw = worst(records, key)
        beta, matrices = witnesses[draw]
        fixed = beta if mode=="physical_beta" else None
        (_, c, ld_c, it_c), (_, e, ld_e, it_e) = [
            iterate(nominal, y, prediction, nominal_prior, nominal.alpha_prior_vec, fixed)
            for prediction in matrices
        ]
        frozen = next(row["fits"][key]["evolving_minus_constant"] for row in records if row["draw_id"]==draw)
        refined[key] = {
            "draw_id": draw, "frozen_difference": frozen, "iterated_difference": e-c,
            "logdet_difference_at_iterated_solution": ld_e-ld_c,
            "iterations": [it_c,it_e],
        }
    output = {
        "points": len(y),
        "draws": len(records),
        "fiducial_replay_beta_deg": float(np.rad2deg(params[0])),
        "fiducial_replay_quadratic_with_prior": q0,
        "fiducial_iterations": it,
        "templates_sha256": hashlib.sha256(args.templates.read_bytes()).hexdigest(),
        "records": records, "iterated_witnesses": refined,
    }
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")

if __name__ == "__main__":
    main()
