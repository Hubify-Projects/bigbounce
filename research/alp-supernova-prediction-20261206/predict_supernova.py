"""Score two supernova releases against frozen CMB and CMB+BAO cosmologies."""
import argparse
import hashlib
import json
from pathlib import Path

import camb
import numpy as np
from scipy.linalg import cholesky, cho_solve, solve_triangular
from scipy.optimize import brentq

from profile import C_KMS, COORD, configure

SURVEYS = {
    "Pantheon+": ("pantheon.dat", "pantheon.cov", None, "m_b_corr", 0.01),
    "DES-SN5YR v1.2": ("des.csv", "des.cov.gz", ",", "MU", 0.0),
}


def read_survey(root, spec):
    name, cov_name, delimiter, magnitude, redshift_cut = spec
    columns = ("zHD", "zHEL", magnitude)
    if magnitude == "MU":
        columns += ("MUERR_FINAL",)
    rows = np.genfromtxt(root / name, delimiter=delimiter, names=True, usecols=columns)
    keep = rows["zHD"] > redshift_cut
    packed = np.loadtxt(root / cov_name)
    count = len(rows)
    if packed.shape != (count * count + 1,) or packed[0] != count:
        raise ValueError(f"Covariance dimensions do not match {name}")
    cov = packed[1:].reshape(count, count)
    if magnitude == "MU":
        # DES v1.2 releases the additional systematic covariance. Its
        # statistical uncertainties are stored in the Hubble diagram.
        cov.flat[::count + 1] += rows["MUERR_FINAL"] ** 2
    cov = cov[np.ix_(keep, keep)]
    if not np.allclose(cov, cov.T, rtol=0, atol=1e-10):
        raise ValueError(f"Covariance is not symmetric for {name}")
    return rows[keep], rows[magnitude][keep], cholesky(cov, lower=True)


def background(model, parameters, accuracy):
    values = [parameters[key] for key in COORD]

    def setup(vacuum):
        return camb.get_background(configure(model, values, vacuum, accuracy, 7300), no_thermo=True)

    hubble = values[0]
    vacuum = 1.0 if model[0] is None else brentq(lambda v: setup(v).hubble_parameter(0.)/hubble-1., 0.90, 1., xtol=1e-11)
    prediction = setup(vacuum)
    if abs(prediction.hubble_parameter(0.) - hubble) >= 1e-6:
        raise ValueError("The flatness solve did not recover the fitted Hubble rate")
    return prediction, vacuum


def distances(theory, rows):
    z, zhel = rows["zHD"], rows["zHEL"]
    chi = (1 + z) * theory.angular_diameter_distance(z)
    # Independent Gauss-Legendre quadrature for the flat comoving distance.
    points, weights = np.polynomial.legendre.leggauss(48)
    grid = z[:, None] * (points + 1) / 2
    expansion = theory.hubble_parameter(grid.ravel()).reshape(grid.shape)
    integral = C_KMS * z / 2 * ((1 / expansion) @ weights)
    relative = np.max(np.abs(integral / chi - 1))
    if relative > 2e-5:
        raise ValueError(f"Comoving distance quadrature disagrees by {relative}")
    return 25 + 5 * np.log10((1 + zhel) * chi), relative


def score(observed, predicted, root):
    ones = np.ones_like(observed)
    residual = observed - predicted
    basis = solve_triangular(root, ones, lower=True)
    white = solve_triangular(root, residual, lower=True)
    offset = float((basis @ white)/(basis @ basis))
    projected = white - offset * basis
    value = float(projected @ projected)
    adjusted = residual - offset
    direct = float(adjusted @ cho_solve((root, True), adjusted))
    if abs(value - direct) > 1e-8:
        raise ValueError("Projected and direct covariance scores disagree")
    return value, offset, projected


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("draws", "cmb_profile", "joint_profile", "data", "output"):
        parser.add_argument(path, type=Path)
    args = parser.parse_args()
    draws = {None: (None, 0.)}
    with np.load(args.draws) as values:
        draws.update({int(d): (float(angle), 10**float(mass)) for d, angle, mass in zip(
            values["ids"], values["angle"], values["log_mass"], strict=True
        )})
    inputs = {name: read_survey(args.data, spec) for name, spec in SURVEYS.items()}
    results = {}
    for training, path in (("cmb", args.cmb_profile), ("cmb_bao", args.joint_profile)):
        results[training] = []
        frozen = json.loads(path.read_text())["results"]
        if {row["draw_id"] for row in frozen} != {None, 78555, 91551, 8244, 17751} or len(frozen) != 5:
            raise ValueError("Expected the five archived CMB or CMB+BAO fits")
        baseline = {}
        for row in sorted(frozen, key=lambda row: row["draw_id"] is not None):
            draw = row["draw_id"]
            evaluations = []
            for accuracy in (1.0, 1.3):
                theory, vacuum = background(draws[draw], row["fit_parameters"], accuracy)
                surveys = {}
                for label, (rows, observed, root) in inputs.items():
                    prediction, distance_delta = distances(theory, rows)
                    chi2, offset, residual = score(observed, prediction, root)
                    # An arbitrary magnitude shift cannot alter the shape score.
                    shifted, _, _ = score(observed, prediction + 0.23, root)
                    if abs(shifted - chi2) > 1e-9:
                        raise ValueError("Absolute magnitude shift changed the shape score")
                    key = (accuracy, label)
                    if draw is None:
                        baseline[key] = residual
                    control = baseline[key]
                    difference = control - residual
                    separation = float(np.linalg.norm(difference))
                    delta = chi2 - float(control @ control)
                    if abs(delta - (separation**2 - 2*(control @ difference))) > 1e-9:
                        raise ValueError("Fixed-prediction score contrast identity failed")
                    surveys[label] = {"chi2": chi2, "chi2_minus_lcdm": delta,
                                      "magnitude_offset": offset,
                                      "fixed_prediction_noise_sd": 2*separation,
                                      "distance_quadrature_max_relative": distance_delta}
                evaluations.append({"accuracy": accuracy, "vacuum_fraction": vacuum, "surveys": surveys})
            results[training].append({"draw_id": draw, "fit_parameters": row["fit_parameters"],
                                      "evaluations": evaluations})
    provenance = {path.name: sha256(path) for path in (args.draws, args.cmb_profile, args.joint_profile)}
    for dat, cov, *_ in SURVEYS.values():
        for name in (dat, cov):
            provenance[name] = sha256(args.data / name)
    args.output.write_text(json.dumps({"input_sha256": provenance, "training": results,
        "survey_rows": {name: len(data[0]) for name, data in inputs.items()}},
        allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
