import json
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq
from energy import peak_fraction
from profile import COORD, CENTER

grid = json.loads(Path("grid.json").read_text())
node = next(row for row in grid if row["log10_mass_eV"] == -32.3)
reference = node["angle_boundary_rad"]
profiles = [json.loads(Path(f"profiles/survey{i}-m3-a2.json").read_text()) for i in range(2)]
assert len({profile["mass_eV"] for profile in profiles}) == 1
mass = profiles[0]["mass_eV"]
vectors = [("Reference cosmology", CENTER)]
for profile in profiles:
    fit = profile["result"]["fits"]["with_lensing"]
    assert fit["converged"]
    parameters = np.array([fit["fit_parameters"][key] for key in COORD])
    expected = fit["energy_peak"]["lower"]
    recovered = peak_fraction((profile["angle_rad"], mass), parameters)["lower"]
    assert abs(recovered - expected) < 1e-10
    vectors.append((profile["result"]["survey"], parameters))

rows = []
for label, parameters in vectors:
    @lru_cache(maxsize=None)
    def peak(fraction):
        return peak_fraction((fraction * reference, mass), parameters)

    fractions = (.98, .99, 1.0, 1.01, 1.02)
    samples = [{"fraction_of_reference_angle": fraction, **peak(fraction)} for fraction in fractions]
    assert all(prior["upper"] < next_sample["lower"] for prior, next_sample in zip(samples, samples[1:]))
    conservative = brentq(lambda t: peak(t)["upper"] - .01, .98, 1.02, xtol=1e-8)
    upper = brentq(lambda t: peak(t)["lower"] - .01, .98, 1.02, xtol=1e-8)
    assert conservative <= upper
    rows.append({"survey": label, "cap_fraction_of_reference_angle": [conservative, upper],
                 "cap_angle_rad": [reference * conservative, reference * upper], "samples": samples})
    print(label, rows[-1]["cap_fraction_of_reference_angle"], flush=True)

Path(sys.argv[1]).write_text(json.dumps(
    {"scope": "Fixed cosmological vectors; cap calculation without likelihood refit",
     "reference_angle_rad": reference, "mass_eV": mass, "rows": rows}, indent=2) + "\n")
