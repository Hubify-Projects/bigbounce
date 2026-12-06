"""Freeze the mass and angle grid before evaluating any grid likelihood."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from energy import peak_fraction

LOG_MASSES = (-35., -34., -33., -32.3, -32., -31., -30.)
ANGLE_FRACTIONS = (.5, .8, .98)
ANGLE_MIN = .01
ANGLE_MAX = np.pi - .001
CAP = .01


def grid_at_mass(log_mass):
    mass = 10.**log_mass

    def fraction(angle):
        return peak_fraction((angle, mass), samples=5001)["lower"]

    # Walk in angle to use the first observed crossing and record the bracket.
    lower = ANGLE_MIN
    boundary = ANGLE_MAX
    first_crossing = None
    for upper in np.geomspace(ANGLE_MIN, ANGLE_MAX, 33)[1:]:
        try:
            capped = fraction(upper) >= CAP
        except ValueError as exc:
            if str(exc) != "f(a) and f(b) must have different signs":
                raise
            capped = True
        if capped:
            def inside(angle):
                try:
                    return fraction(angle) - CAP
                except ValueError as exc:
                    if str(exc) != "f(a) and f(b) must have different signs":
                        raise
                    return 1.
            boundary = brentq(inside, lower, upper, xtol=1e-7)
            first_crossing = [float(lower), float(upper)]
            break
        lower = upper

    points = []
    for angle_fraction in ANGLE_FRACTIONS:
        angle = max(ANGLE_MIN, angle_fraction * boundary)
        reference = peak_fraction((angle, mass))
        if reference["upper"] >= CAP:
            raise ValueError(f"Reference point exceeds the energy cap at {log_mass}, {angle}")
        points.append({"angle_fraction": angle_fraction, "angle_rad": angle, "reference_peak": reference})
    return {"log10_mass_eV": log_mass, "angle_boundary_rad": boundary,
            "first_crossing_bracket_rad": first_crossing, "points": points}


if __name__ == "__main__":
    assert peak_fraction((None, 0.))["upper"] < 1.e-12
    design = []
    for log_mass in LOG_MASSES:
        row = grid_at_mass(log_mass)
        design.append(row)
        print(log_mass, row["angle_boundary_rad"], flush=True)
    Path("grid.json").write_text(json.dumps(design, indent=2, allow_nan=False) + "\n")
