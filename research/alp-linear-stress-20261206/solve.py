"""CDM-frame linear ALP stress on a fixed CAMB metric, for archived histories."""
import argparse
import hashlib
import json
from pathlib import Path

import camb
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

H0 = 67.36
C_KMS = 299792.458
H0_EV = 1.44e-33  # archive convention for the eV conversion
ALPHA = 1/137.035999084
OMCH2 = 0.1200
K = np.array([0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03])
Z_EPOCHS = np.array([1088.8, 30., 7.7, 1., 0.])


def metric(start, samples, accuracy):
    params = camb.set_params(H0=H0, ombh2=0.02237, omch2=OMCH2, mnu=.06, tau=.0544,
                             As=2.10055e-9, ns=.9649)
    params.WantCls = False
    params.set_matter_power(redshifts=[0.], kmax=.1, silent=True)
    params.set_accuracy(AccuracyBoost=accuracy, lAccuracyBoost=accuracy, lSampleBoost=accuracy)
    cosmo = camb.get_results(params)
    x = np.linspace(start, 0., samples)
    z = np.expm1(-x)
    lcdm = cosmo.get_redshift_evolution(K, z, vars=["delta_cdm"])[:, :, 0].T
    assert np.all(np.isfinite(lcdm)) and np.all(lcdm > 0)
    return CubicSpline(x, np.log(cosmo.hubble_parameter(z)/H0)), CubicSpline(x, lcdm)


def trajectory(theta_i, log_mass, x0, x, log_e, cdm, form, driven=True):
    mass2 = (10**log_mass/H0_EV)**2
    wave2 = (C_KMS*K/H0)**2
    edot = log_e.derivative()
    cdm_dot = cdm.derivative()

    def rhs(n, state):
        theta, momentum = state[:2]
        u, v = state[2:].reshape(2, len(K))
        e = np.exp(log_e(n))
        source = cdm_dot(n) if driven else 0.
        frequency = wave2*np.exp(-2*n) + mass2*np.cos(theta)
        if form == "momentum":
            return np.r_[momentum/e, -3*momentum-mass2*np.sin(theta)/e,
                         v/e, -3*v-frequency*u/e + momentum*source]
        damping = 3+edot(n)
        return np.r_[momentum, -damping*momentum-mass2*np.sin(theta)/e**2,
                     v, -damping*v-frequency*u/e**2 + momentum*source]

    tight = form == "derivative"
    sol = solve_ivp(rhs, (x0, 0.), np.r_[theta_i, np.zeros(1+2*len(K))],
                    method="DOP853", t_eval=x, rtol=2e-11 if tight else 2e-9,
                    atol=2e-15 if tight else 2e-13, max_step=.009 if tight else .023)
    if not sol.success:
        raise RuntimeError(sol.message)
    theta, p = sol.y[:2]
    u, v = sol.y[2:].reshape(2, len(K), -1)
    e = np.exp(log_e(x))
    if tight:
        p = p*e
        v = v*e
    kinetic = p*v
    potential = mass2*np.sin(theta)*u
    cdm_stress = 3*OMCH2/(H0/100)**2*np.exp(-3*x)*cdm(x).T
    bg_fraction = (p**2/2 + 2*mass2*np.sin(theta/2)**2)/(3*e**2)
    return theta, u, (kinetic+potential)/cdm_stress, (kinetic-potential)/cdm_stress, bg_fraction


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixed", type=Path)
    ap.add_argument("--radiation", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--refine", action="store_true")
    args = ap.parse_args()
    fields = ("angle", "log_mass", "coupling")
    with np.load(args.fixed) as f:
        if args.radiation:
            with np.load(args.radiation) as r:
                ids = r["targets"]
                ids = ids[r["radiation"][ids, 3] < .01]
            angles, masses, charges = (f[v][ids] for v in fields)
        else:
            ids = f["ids"]
            angles, masses, charges = (f[v] for v in fields)
    assert len(ids) == len(set(ids)) == 58
    start = -np.log(3.e6 if args.refine else 1.e6)
    log_e, cdm = metric(start, 6401 if args.refine else 3201, 1.4 if args.refine else 1.)
    epochs = -np.log1p(Z_EPOCHS)
    x = np.unique(np.r_[np.linspace(start, 0., 1501), epochs])
    pos = np.searchsorted(x, epochs)
    form = "derivative" if args.refine else "momentum"
    rho, pressure, fraction, beta, field, max_bg, max_rho = [], [], [], [], [], [], []
    for angle, mass, charge in zip(angles,masses,charges,strict=True):
        theta, u, dr, dp, bg = trajectory(angle, mass, start, x, log_e, cdm, form)
        rho.append(dr[:,pos])
        pressure.append(dp[:,pos])
        field.append(u[:,pos])
        fraction.append(bg[pos])
        max_bg.append(np.max(bg))
        max_rho.append(np.max(abs(dr[:,x >= epochs[0]]),axis=1))
        beta.append(np.rad2deg(ALPHA*charge*(theta[pos]-theta[-1])/(4*np.pi)))
    zero = trajectory(angles[0], masses[0], start, x, log_e, cdm, form, driven=False)
    assert np.all(zero[1] == 0) and np.all(zero[2] == 0)
    np.savez_compressed(args.output, ids=ids, k=K, redshift=Z_EPOCHS, rho=rho, pressure=pressure,
                        beta=beta, field=field, fraction=fraction, max_bg=max_bg, max_rho=max_rho,
                        log_mass=masses, gamma_start=start)
    for path in (args.fixed, args.radiation):
        if path:
            print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
    print(json.dumps({"form":form,"draws":len(ids),"refine":args.refine,"max_density_to_cdm":float(np.max(max_rho)),
                      "largest_background_fraction":float(np.max(max_bg))}))

if __name__ == "__main__":
    main()
