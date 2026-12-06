"""Reassemble the paper's linear EB/TB residuals as a dense design matrix."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from act_dr6_analysis.binning import BandPowers
from act_dr6_analysis.mle import MLE
from run import BANDS, PI_PRIOR

def design(estimator):
    side = estimator.trimSize
    matrix = np.zeros((2 * side, estimator.Nvar))
    observed = np.empty(2 * side)
    bp = estimator.bandpower
    for i, j in estimator.IJidx:
        start = estimator.trimIdx[f"({i}, {j})"]["start"]
        end = estimator.trimIdx[f"({i}, {j})"]["end"]
        selection = np.isin(bp.g_b, np.intersect1d(bp.conf[BANDS[i]]["b"], bp.conf[BANDS[j]]["b"]))
        eb, tb = slice(start, end), slice(side + start, side + end)
        observed[eb] = estimator.Db_EBo_ij[i, j, selection]
        observed[tb] = estimator.Db_TBo_ij[i, j, selection]
        matrix[eb, 0] = 2*(estimator.Db_EEc_ij[i, j, selection] -
                             estimator.Db_BBc_ij[i, j, selection])
        matrix[eb, i + 1] -= 2*estimator.Db_BBo_ij[i, j, selection]
        matrix[eb, j + 1] += 2*estimator.Db_EEo_ij[i, j, selection]
        matrix[eb, j + 6] = estimator.Db_TEc_ij[i, j, selection]
        matrix[tb, 0] = 2*estimator.Db_TEc_ij[i, j, selection]
        matrix[tb, j + 1] = 2*estimator.Db_TEo_ij[i, j, selection]
        matrix[tb, j + 6] = estimator.Db_TTc_ij[i, j, selection]
    return observed, matrix

def iterate(estimator, observed, matrix, mean, prior):
    theta = np.zeros(estimator.Nvar)
    prior_root = cholesky(prior, lower=True)
    prior_design = np.zeros((5, estimator.Nvar))
    prior_design[:, 1:6] = solve_triangular(prior_root, np.eye(5), lower=True)
    target = solve_triangular(prior_root, mean, lower=True)
    for step in range(1, 20):
        cov = estimator.cov.build_cov(theta)
        relative_asymmetry = float(np.linalg.norm(cov-cov.T)/np.linalg.norm(cov))
        if relative_asymmetry > 1e-11:
            raise RuntimeError(f"Spectral covariance is asymmetric: {relative_asymmetry:g}")
        root = cholesky((cov+cov.T)/2, lower=True)
        white = solve_triangular(root, np.column_stack((observed, matrix)), lower=True)
        augmented = np.vstack((white[:, 1:], prior_design))
        rhs = np.r_[white[:, 0], target]
        updated, _, rank, _ = np.linalg.lstsq(augmented, rhs, rcond=None)
        if rank != estimator.Nvar:
            raise RuntimeError(f"Rank {rank}, expected {estimator.Nvar}")
        if np.max(abs(theta-updated)) < 1e-12:
            theta = updated
            break
        theta = updated
    else:
        raise RuntimeError("Iteration did not converge")
    cov_fit = np.linalg.inv(augmented.T @ augmented)
    resid = white[:, 0] - white[:, 1:] @ theta
    beta = float(np.rad2deg(theta[0]))
    sigma = float(np.rad2deg(np.sqrt(cov_fit[0, 0])))
    return {
        "beta_deg": beta,
        "sigma_deg": sigma,
        "beta_over_sigma": beta/sigma,
        "alpha_deg": np.rad2deg(theta[1:6]).tolist(),
        "leakage": theta[6:].tolist(),
        "data_chi2": float(resid @ resid),
        "iterations": step,
        "relative_spectral_covariance_asymmetry": relative_asymmetry,
        "relative_inverse_normal_asymmetry": float(np.linalg.norm(cov_fit-cov_fit.T)/np.linalg.norm(cov_fit)),
        "beta_per_prior_mean_frozen": np.linalg.solve(prior, cov_fit[0, 1:6]).tolist(),
    }

def main(output):
    estimator = MLE(
        BANDS, "abg", "EBxTB", BandPowers("baseline"),
        alpha_prior_file=PI_PRIOR, exclude_auto_spectra=False,
        include_off_diagonal_obs_blocks=True, ell_diagonal=False,
    )
    estimator.load_data()
    observed, matrix = design(estimator)
    prior = estimator.alpha_prior_cov
    origin = estimator.alpha_prior_vec
    common = np.full(5, np.deg2rad(.05))
    cases = {
        "baseline": (origin, prior),
        "uniform_plus_50_mdeg": (origin+common, prior),
        "uniform_minus_50_mdeg": (origin-common, prior),
        "add_uniform_50_mdeg_sigma": (origin, prior+np.outer(common, common)),
    }
    result = {}
    for name, (mean, cov) in cases.items():
        result[name] = iterate(estimator, observed, matrix, mean, cov)
        print(name, result[name], flush=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
