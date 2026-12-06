"""Check the ACT remapping by injecting a known change on top of the observed vector."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from direct import design
from score import estimator_for, fit, iterate, root_for, selected_bins, source_matrix

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("templates", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
estimator = estimator_for()
estimator.load_data()
y, matrix = design(estimator)
chol = cholesky(estimator.alpha_prior_cov, lower=True)
mean = estimator.alpha_prior_vec
params, _, _, _ = iterate(estimator, y, matrix, chol, mean)
root = root_for(estimator, params)
keys = selected_bins(estimator)
injected = .031
result = []
with np.load(args.templates) as t:
    row = int(np.argmax(t["log_mass"]))
    for name, template in zip(("constant", "evolving"), t["spectra_dl"][row]):
        design_matrix = source_matrix(matrix, template, keys, t["beta_peak_rad"][row])
        # Construct the injection from the binned μK² spectra directly.
        addition = (injected / np.rad2deg(t["beta_peak_rad"][row])) * np.concatenate(template[:, keys])
        before, after = [fit(solve_triangular(root, np.column_stack((observed, design_matrix)),
                                            lower=True), chol, mean)[0]
                         for observed in (y, y+addition)]
        beta_delta = float(np.rad2deg(after[0]-before[0]))
        assert abs(beta_delta-injected) < 1e-9
        assert np.max(abs(after[1:]-before[1:])) < 1e-10
        result.append(dict(template=name, draw_id=int(t["ids"][row]), injected_deg=injected,
                           recovered_deg=beta_delta))
args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
