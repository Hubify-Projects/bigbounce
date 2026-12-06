"""Compare released, transpose-only, and independently assembled normal systems."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from act_dr6_analysis.binning import BandPowers
from act_dr6_analysis.mle import MLE
from direct import design
from run import BANDS, PI_PRIOR

def evaluated(matrix, rhs):
    theta = np.linalg.solve(matrix, rhs)
    inverse = np.linalg.inv(matrix)
    return {
        "beta_deg": float(np.rad2deg(theta[0])),
        "reported_sigma_deg": float(np.rad2deg(np.sqrt(inverse[0, 0]))),
        "relative_matrix_asymmetry": float(np.linalg.norm(matrix-matrix.T)/np.linalg.norm(matrix)),
    }

def compare(direct_baseline):
    estimator = MLE(
        BANDS, "abg", "EBxTB", BandPowers("baseline"),
        alpha_prior_file=PI_PRIOR, exclude_auto_spectra=False,
        include_off_diagonal_obs_blocks=True, ell_diagonal=False,
    )
    estimator.load_data()
    theta = np.r_[np.deg2rad(direct_baseline["beta_deg"]),
                  np.deg2rad(direct_baseline["alpha_deg"]), direct_baseline["leakage"]]
    covariance = estimator.cov.build_cov(theta)
    relative_asymmetry = np.linalg.norm(covariance-covariance.T)/np.linalg.norm(covariance)
    if relative_asymmetry > 1e-11:
        raise RuntimeError("Unexpected asymmetric spectral covariance")
    root = cholesky((covariance+covariance.T)/2, lower=True)
    released_theta, released_inverse, _ = estimator.ls.solve_abg(np.linalg.inv(covariance))
    released_normal = np.linalg.inv(released_inverse)
    released_rhs = released_normal @ released_theta
    alpha, gamma = slice(1, 6), slice(6, 11)
    upper = released_normal[alpha, gamma]
    lower = released_normal[gamma, alpha]
    if np.linalg.norm(lower)/np.linalg.norm(upper) > 1e-12:
        raise RuntimeError("Released lower block is not numerically empty")
    transpose_only = released_normal.copy()
    transpose_only[gamma, alpha] = upper.T

    y, x = design(estimator)
    white = solve_triangular(root, np.column_stack((y, x)), lower=True)
    design_white = white[:, 1:]
    direct_normal = design_white.T @ design_white
    direct_normal[alpha, alpha] += estimator.invCov_p_a
    direct_rhs = design_white.T @ white[:, 0]
    direct_rhs[alpha] += estimator.invCov_p_a @ estimator.alpha_prior_vec
    conditioned = np.sqrt(np.diag(direct_normal))
    scaled_delta = (transpose_only-direct_normal)/conditioned[:, None]/conditioned[None, :]
    labels = ["beta"] + ["alpha_"+band for band in BANDS] + ["gamma_"+band for band in BANDS]
    index = np.unravel_index(np.argmax(abs(scaled_delta)), scaled_delta.shape)
    residual_asymmetry = released_normal-released_normal.T
    residual_asymmetry[alpha, gamma] = 0
    residual_asymmetry[gamma, alpha] = 0

    return {
        "frozen_at": "independently assembled fit at its converged zero-mean prior solution",
        "relative_spectral_covariance_asymmetry": float(relative_asymmetry),
        "released_lower_to_upper_norm": float(np.linalg.norm(lower)/np.linalg.norm(upper)),
        "upper_block_relative_difference_from_independent": float(
            np.linalg.norm(upper-direct_normal[alpha, gamma])/np.linalg.norm(direct_normal[alpha, gamma])),
        "rhs_relative_difference": float(np.linalg.norm(released_rhs-direct_rhs)/np.linalg.norm(direct_rhs)),
        "relative_released_asymmetry_outside_alpha_gamma": float(
            np.linalg.norm(residual_asymmetry)/np.linalg.norm(released_normal)),
        "largest_scaled_matrix_difference_after_transpose": {
            "row": labels[index[0]], "column": labels[index[1]], "difference": float(scaled_delta[index]),
        },
        "transpose_only_relative_scaled_normal_difference_from_independent": float(
            np.linalg.norm(scaled_delta)
            / np.linalg.norm(direct_normal/conditioned[:, None]/conditioned[None, :])),
        "released": evaluated(released_normal, released_rhs),
        "transpose_only": evaluated(transpose_only, released_rhs),
        "independent": evaluated(direct_normal, direct_rhs),
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("independent_result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compare(json.loads(args.independent_result.read_text())["baseline"])
    report = json.dumps(result, indent=2, allow_nan=False)+"\n"
    args.output.write_text(report)
    print(report, end="")
