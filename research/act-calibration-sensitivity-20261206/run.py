"""Move ACT DR6 optics prior means and covariance in the released fit."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from act_dr6_analysis.binning import BandPowers
from act_dr6_analysis.mle import MLE

BANDS = ["pa4_f220", "pa5_f090", "pa5_f150", "pa6_f090", "pa6_f150"]
PI_PRIOR = "diag0.09-0.09-0.11_PA90_pa456"
COMMON_DEG = .05

def fitted(estimator, prior_mean, prior_cov):
    start = time.monotonic()
    estimator.ls.a_vec = prior_mean
    estimator.ls.a_invcov = np.linalg.inv(prior_cov)
    result = estimator.solve(save=False, verbose=False)
    parameters = result["angs/rad"][-1]
    cov = result["covariance/rad^2"][-1]
    beta = float(np.rad2deg(parameters[0]))
    sigma = float(np.rad2deg(result["sigma/rad"][-1][0]))
    return {
        "prior_mean_deg": np.rad2deg(prior_mean).tolist(),
        "beta_deg": beta,
        "sigma_deg": sigma,
        "beta_over_sigma": beta / sigma,
        "alpha_deg": np.rad2deg(parameters[1:6]).tolist(),
        "leakage": parameters[6:].tolist(),
        "data_chi2": float(result["chi square"]),
        "iterations": len(result["angs/rad"]) - 1,
        "elapsed_seconds": time.monotonic() - start,
    }, cov

def run():
    estimator = MLE(
        BANDS, "abg", "EBxTB", BandPowers("baseline"),
        alpha_prior_file=PI_PRIOR, exclude_auto_spectra=False,
        include_off_diagonal_obs_blocks=True, ell_diagonal=False,
    )
    estimator.load_data()
    origin = estimator.alpha_prior_vec
    prior = estimator.alpha_prior_cov
    baseline, cov = fitted(estimator, origin, prior)
    assert round(baseline["beta_deg"], 3) == .215
    assert round(baseline["sigma_deg"], 3) == .074

    slope = np.linalg.solve(prior, cov[0, 1:6])
    prior_direction = np.linalg.solve(prior, np.ones(5))
    tau = np.deg2rad(COMMON_DEG)
    denominator = 1/tau**2 + prior_direction.sum() - (
        prior_direction @ cov[1:6, 1:6] @ prior_direction
    )
    fixed_variance = cov[0, 0] + (
        (cov[0, 1:6] @ prior_direction) * (prior_direction @ cov[1:6, 0])
        / denominator
    )
    gain = float(np.sqrt(slope @ prior @ slope))
    null_shift = -(np.deg2rad(baseline["beta_deg"]) / gain**2) * (prior @ slope)
    common = np.full(5, np.deg2rad(COMMON_DEG))
    null_at_common = -baseline["beta_deg"] / slope.sum()
    changes = {
        "uniform_plus_50_mdeg": (common, prior),
        "uniform_minus_50_mdeg": (-common, prior),
        "pa5_plus_50_mdeg": (common * [0, 1, 1, 0, 0], prior),
        "zero_beta_minimum_prior_norm": (null_shift, prior),
        "add_uniform_50_mdeg_sigma": (np.zeros(5), prior + np.outer(common, common)),
    }
    result = {
        "bands": BANDS,
        "baseline": baseline,
        "local_response": {
            "beta_per_prior_mean": slope.tolist(),
            "sum": float(slope.sum()),
            "array_response": [float(slope[0]), float(slope[1:3].sum()), float(slope[3:5].sum())],
            "beta_sd_from_unit_mean_ellipsoid_deg": float(np.rad2deg(gain)),
            "common_offset_for_zero_beta_deg": float(null_at_common),
            "min_prior_mean_shift_norm_for_zero_beta": float(
                np.sqrt(null_shift @ np.linalg.solve(prior, null_shift))),
            "sigma_after_common_variance_frozen_deg": float(np.rad2deg(np.sqrt(fixed_variance))),
            "inverse_normal_relative_asymmetry": float(
                np.linalg.norm(cov-cov.T)/np.linalg.norm(cov)
            ),
            "prior_covariance_deg2": (prior * (180/np.pi)**2).tolist(),
            "inverse_normal_beta_alpha_deg2": (cov[:6, :6] * (180/np.pi)**2).tolist(),
        },
        "refits": {},
    }
    print("baseline", baseline, flush=True)
    print("local_response", result["local_response"], flush=True)
    for name, (delta, matrix) in changes.items():
        fit, _ = fitted(estimator, origin + delta, matrix)
        fit["linear_beta_prediction_deg"] = float(baseline["beta_deg"] + np.rad2deg(slope @ delta))
        fit["delta_data_chi2"] = fit["data_chi2"] - baseline["data_chi2"]
        result["refits"][name] = fit
        print(name, fit, flush=True)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(), indent=2, allow_nan=False) + "\n")
