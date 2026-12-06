"""Verify the frozen-score replay and Dovekie scores with the direct quadratic form."""
import argparse
import json
from pathlib import Path

import numpy as np

from predict_supernova import background
from refit import dovekie

parser = argparse.ArgumentParser(description=__doc__)
for name in ("draws", "prior", "fit", "dovekie_data", "output"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
prior = {row["draw_id"]: row["evaluations"][0]["surveys"]
         for row in json.loads(args.prior.read_text())["training"]["cmb_bao"]}
fit = json.loads(args.fit.read_text())
z, zhel, observed, whiten = dovekie(args.dovekie_data)
with np.load(args.dovekie_data / "dovekie.precision.npz") as source:
    packed = source[source.files[1]]
dimension = len(observed)
precision = np.zeros((dimension, dimension))
index = np.triu_indices(dimension)
precision[index] = packed
precision += np.triu(precision, 1).T
with np.load(args.draws) as values:
    index = int(np.flatnonzero(values["ids"] == 17751).item())
    models = {None: (None, 0.), 17751: (float(values["angle"][index]), 10**float(values["log_mass"][index]))}
base_residual = np.linspace(-0.13, 0.19, dimension)
metric_error = abs(float((whiten(base_residual)**2).sum()) - float(base_residual @ precision @ base_residual))
if metric_error > 1e-9:
    raise ValueError("Packed precision and its whitened norm disagree")
replay = []
for row in fit["results"]:
    draw = row["draw_id"]
    survey = row["survey"]
    if survey != "DES-Dovekie":
        delta = abs(row["initial_smooth_scores"][2] - prior[draw][survey]["chi2"])
    else:
        theory, _ = background(models[draw], row["fit_parameters"], 1.25)
        modulus = 25 + 5*np.log10((1+zhel)*(1+z)*theory.angular_diameter_distance(z))
        residual = observed - modulus
        weight = precision.sum(axis=0)
        intercept = (weight @ residual)/weight.sum()
        adjusted = residual-intercept
        direct = float(adjusted @ precision @ adjusted)
        delta = abs(row["evaluations"][-1]["SN"] - direct)
    if delta > 1e-6:
        raise ValueError(f"Replay mismatch for {survey}, {draw}: {delta}")
    replay.append({"survey":survey, "draw_id":draw, "difference":delta})
args.output.write_text(json.dumps({"precision_quadratic_error":metric_error, "checks":replay},
                                  indent=2, allow_nan=False)+"\n")
