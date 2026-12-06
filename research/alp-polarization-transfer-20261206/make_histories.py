"""Prepare rotation histories for the 58 energy- and angle-selected ALP draws."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

def source(path):
    spec = importlib.util.spec_from_file_location("alp_radiation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def stats(values):
    return [float(x) for x in np.percentile(values, [0, 25, 50, 75, 100])]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("radiation_driver", "fixed", "radiation", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    module = source(args.radiation_driver)
    coupled = module.coupled
    alc = module.ALP
    with np.load(args.fixed) as f, np.load(args.radiation) as r:
        ids = r["targets"]
        ids = ids[r["radiation"][ids, 3] < module.CUT]
        angle, mass, charge = (f[key][ids] for key in ("angle", "log_mass", "coupling"))
        archived = np.rad2deg(alc.ALPHA_EM*charge*r["radiation"][ids, 0]/(4*np.pi))
    assert len(ids) == 58 and np.all((archived > .220) & (archived < .334))
    start = coupled.baseline.START
    z = np.unique(np.r_[np.expm1(np.linspace(0, -start, 1601)), alc.Z_REC, 7.7])
    grid = -np.log1p(z)
    beta = []
    for initial, log_mass, coefficient in zip(angle, mass, charge):
        ratio = 10**log_mass / alc.H0_EV
        def rhs(x, state):
            theta, momentum = state
            total = coupled.other(x, module.VACUUM, module.RADIATION)
            hubble = math.sqrt(total + coupled.density(theta, momentum, ratio))
            return momentum/hubble, -3*momentum-ratio**2*np.sin(theta)/hubble
        sol = solve_ivp(rhs, (start, 0.), (initial, 0.), method="DOP853",
                        rtol=1e-10, atol=1e-13, dense_output=True, max_step=.0125)
        if not sol.success:
            raise RuntimeError(f"Integration failed at mass {log_mass}")
        theta_today = sol.y[0, -1]
        theta = sol.sol(grid)[0]
        beta.append(np.rad2deg(alc.ALPHA_EM*coefficient*(theta-theta_today)/(4*np.pi)))
    beta = np.asarray(beta)
    rec = np.searchsorted(z, alc.Z_REC)
    reion = np.searchsorted(z, 7.7)
    delta = beta[:, reion] - beta[:, rec]
    named = {
        "lightest": int(np.argmin(mass)),
        "median_mass": int(np.argsort(mass)[len(ids)//2]),
        "heaviest": int(np.argmax(mass)),
        "largest_reionization_difference": int(np.argmax(abs(delta))),
    }
    assert np.max(abs(beta[:, 0])) < 1e-12
    assert np.max(abs(beta[:, rec]-archived)) < 2e-6
    result = {
        "draws": len(ids),
        "percentiles": [0, 25, 50, 75, 100],
        "log10_mass_eV": stats(mass),
        "recombination_z": alc.Z_REC,
        "reionization_probe_z": 7.7,
        "beta_reion_minus_rec_deg": stats(delta),
        "max_rec_diff_from_archive_deg": float(np.max(abs(beta[:, rec]-archived))),
        "cases": {
            label: dict(draw_id=int(ids[row]), log10_mass_eV=float(mass[row]),
                        beta_rec_deg=float(beta[row, rec]), beta_reion_deg=float(beta[row, reion]))
            for label, row in named.items()
        },
        "input_sha256": {"fixed": file_hash(args.fixed), "radiation": file_hash(args.radiation)},
    }
    np.savez_compressed(args.output, z=z, beta_deg=beta, ids=ids, log_mass=mass, beta_rec_deg=beta[:, rec])
    print(json.dumps(result, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
