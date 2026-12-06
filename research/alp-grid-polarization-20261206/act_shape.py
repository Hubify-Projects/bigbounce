"""Profile a noiseless evolving ACT template against the constant-rotation design."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular

from direct import design
from score import estimator_for, fit, iterate, root_for, selected_bins, source_matrix
from run import PI_PRIOR


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("templates", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    instrument = estimator_for(PI_PRIOR)
    instrument.load_data()
    y, matrix = design(instrument)
    prior_root = cholesky(instrument.alpha_prior_cov, lower=True)
    nominal, _, _, _ = iterate(instrument, y, matrix, prior_root, instrument.alpha_prior_vec)
    common_covariance = root_for(instrument, nominal)
    indexes = selected_bins(instrument)
    results = []
    with np.load(args.templates) as data:
        for label,beta,pair in zip(data["ids"],data["beta_peak_rad"],data["spectra_dl"],strict=True):
            constant,evolved = [source_matrix(matrix,template,indexes,beta) for template in pair]
            target = beta*evolved[:,0]
            whitened = solve_triangular(common_covariance,np.column_stack((target,constant)),lower=True)
            coefficients,quadratic = fit(whitened,prior_root,np.zeros(5))
            exact_target = beta*constant[:,0]
            exact = solve_triangular(common_covariance,np.column_stack((exact_target,constant)),lower=True)
            _,closed = fit(exact,prior_root,np.zeros(5))
            if closed >= 1.e-15:
                raise ValueError("Constant injection did not close")
            results.append({"draw_id":int(label), "profiled_shape_delta_chi2":quadratic,
                            "constant_injection_closure_chi2":closed,
                            "physical_beta_deg":float(np.rad2deg(beta)),
                            "profiled_constant_beta_deg":float(np.rad2deg(coefficients[0]))})
    args.output.write_text(json.dumps({"scope":"noiseless ACT shape-only distance with common covariance, full constant design and zero-mean calibration perturbations",
                                       "results":results},indent=2,allow_nan=False)+"\n")
