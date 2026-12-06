"""Isolate the deterministic magnitude correction at frozen CMB+BAO backgrounds."""
import json
from pathlib import Path

import numpy as np
from scipy.linalg import solve_triangular

from predict_supernova import SURVEYS, background, read_survey, score

root = Path(".")
previous = root / "../alp-supernova-prediction"
before, old, lower = read_survey(previous / "data", SURVEYS["Pantheon+"])
after, new, corrected_lower = read_survey(root / "data", SURVEYS["Pantheon+"])
assert np.array_equal(lower, corrected_lower)
assert np.array_equal(before["zHD"],after["zHD"]) and np.array_equal(before["zHEL"],after["zHEL"])
with np.load(root / "../alp-linear-stress/draws.npz") as values:
    i = int(np.flatnonzero(values["ids"] == 17751).item())
    models = {None:(None,0.), 17751:(float(values["angle"][i]),10**float(values["log_mass"][i]))}
rows = json.loads((root / "../alp-joint-cmb-bao/joint-results.json").read_text())["results"]
scores = {}
predictions = {}
for row in rows:
    draw = row["draw_id"]
    if draw not in models:
        continue
    theory, _ = background(models[draw], row["fit_parameters"], 1.25)
    z = before["zHD"]
    mu = 25 + 5*np.log10((1 + before["zHEL"])*(1 + z)*theory.angular_diameter_distance(z))
    predictions[draw] = mu
    scores[draw] = [score(data, mu, lower)[0] for data in (old,new)]
difference = np.asarray(scores[17751]) - scores[None]
constant = solve_triangular(lower, np.ones_like(old), lower=True)
constant /= np.linalg.norm(constant)
def project(vector):
    white = solve_triangular(lower,vector,lower=True)
    return white - constant*(constant@white)
expected = -2 * project(new-old) @ project(predictions[17751]-predictions[None])
measured = float(difference[1] - difference[0])
assert abs(measured - expected) < 1e-8
print(json.dumps({"old_paired_sn_chi2":difference[0], "corrected_paired_sn_chi2":difference[1],
                  "paired_change":measured,"linear_prediction":expected},indent=2))
