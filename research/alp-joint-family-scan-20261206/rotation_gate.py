"""Compare the homogeneous recombination-to-today rotation to the prior summary band."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.constants import alpha

from profile import CENTER, COORD
from verify_grid import integrate

ORIGINAL_COUPLING = (4., 60.)
TARGET_BAND_DEG = (.220, .334)
RECOMBINATION_REDSHIFT = 1089.8


def compare(angle, mass, parameters):
    predict, _, _, _ = integrate(angle, mass, parameters)
    recombination = float(predict(-math.log1p(RECOMBINATION_REDSHIFT))[0])
    today = float(predict(0.)[0])
    degrees_per_coefficient = math.degrees(alpha*(recombination-today)/(4*np.pi))
    rotation_range = sorted(c*degrees_per_coefficient for c in ORIGINAL_COUPLING)
    return {"angle_at_recombination":recombination, "angle_today":today,
            "homogeneous_degrees_per_coefficient":degrees_per_coefficient,
            "homogeneous_rotation_range_degrees":rotation_range,
            "overlaps_summary_band":rotation_range[0] <= TARGET_BAND_DEG[1] and
                                     rotation_range[1] >= TARGET_BAND_DEG[0]}


def reference(grid):
    for mass in grid:
        log_mass = mass["log10_mass_eV"]
        for point in mass["points"]:
            yield {"log10_mass_eV":log_mass, "angle_rad":point["angle_rad"],
                   **compare(point["angle_rad"],10.**log_mass,CENTER)}


def endpoint(path):
    document = json.loads(path.read_text())
    if document["angle_rad"] is None:
        raise ValueError("Choose a nonzero-field profile")
    fit = document["result"]["fits"]["with_lensing"]
    parameters = np.array([fit["fit_parameters"][name] for name in COORD])
    return {"id":document["id"], "alternate_start":document["alternate_start"],
            "angle_rad":document["angle_rad"], "mass_eV":document["mass_eV"],
            "parameters":fit["fit_parameters"],
            **compare(document["angle_rad"],document["mass_eV"],parameters)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profiles", nargs="*", type=Path, default=[])
    args = parser.parse_args()
    points = (list(map(endpoint,args.profiles)) if args.profiles else
              list(reference(json.loads(Path("grid.json").read_text()))))
    report = {"scope":"homogeneous endpoint diagnostic; excludes visibility weighting and polarization data likelihood",
              "coupling_bounds":ORIGINAL_COUPLING,"summary_band_degrees":TARGET_BAND_DEG,"points":points}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(sum(p["overlaps_summary_band"] for p in points), "of",len(points),"overlap the summary band")
