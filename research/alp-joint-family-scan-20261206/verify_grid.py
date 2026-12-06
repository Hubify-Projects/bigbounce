"""Independently integrate the registered backgrounds and validate the density cut."""
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

from coupled_pilot import MPL_EV

# Reproduce the mass ratio passed to CAMBER, using its SI constants.
HBAR_J_S = 6.62607015e-34 / (2*math.pi)
JOULE_PER_EV = 1.602176634e-19
PLANCK_TIME = math.sqrt(8*math.pi*6.67430e-11*HBAR_J_S / 299792458.**5)
MPC_IN_KM = 3.085677581e19
from energy import fitted_background
from profile import CENTER


def integrate(angle, mass, parameters):
    model = (angle, mass)
    h0 = parameters[0]
    _, baseline, vacuum = fitted_background(model, parameters)
    log_a = np.linspace(-np.log(3.e6), 0., 18001)
    z = np.expm1(-log_a)
    base = CubicSpline(log_a, (baseline.hubble_parameter(z) / h0)**2)
    constant_change = (vacuum-1.) * baseline.get_Omega("de")
    mu = (mass/MPL_EV) / (PLANCK_TIME*h0/MPC_IN_KM)

    def energy(theta, momentum):
        return (momentum**2/2 + 2*mu**2*np.sin(theta/2)**2)/3

    def rhs(x, y):
        hubble = np.sqrt(base(x) + constant_change + energy(*y))
        return (y[1]/hubble, -3*y[1]-mu**2*np.sin(y[0])/hubble)

    trajectory = solve_ivp(rhs, (log_a[0], 0.), (angle, 0.), method="DOP853",
                           rtol=2e-11, atol=2e-14, max_step=.01, dense_output=True)
    if not trajectory.success:
        raise RuntimeError(trajectory.message)
    return trajectory.sol, base, constant_change, energy


def verify(angle, mass, baseline_peak):
    solution, base, constant_change, energy = integrate(angle, mass, CENTER)
    samples = np.linspace(-np.log(3001.), 0., 16001)
    scalar = energy(*solution(samples))
    denominator = base(samples)+constant_change+scalar
    independent_peak = float(np.max(scalar/denominator))
    difference = float(independent_peak-baseline_peak)
    if abs(difference) > 2.e-6:
        raise ValueError(f"Energy peak disagreement of {difference} at {(angle,mass)}")
    return {"angle_rad":angle, "mass_eV":mass, "reference_peak":baseline_peak,
            "independent_peak":independent_peak, "difference":difference}


if __name__ == "__main__":
    checks = []
    for row in json.loads(Path("grid.json").read_text()):
        for point in row["points"]:
            checks.append(verify(point["angle_rad"], 10.**row["log10_mass_eV"],
                                 point["reference_peak"]["lower"]))
    Path("independent-background.json").write_text(json.dumps(checks, indent=2, allow_nan=False)+"\n")
    print("checked", len(checks), "maximum absolute disagreement", max(abs(x["difference"]) for x in checks))
