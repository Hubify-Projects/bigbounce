"""Compare one CAMBER Einstein–Boltzmann scalar run with flat ΛCDM controls."""
import argparse
import json

import camb
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from solve import H0, K

MPL_EV = 2.435e27
HBAR_EV_S = 6.582119569e-16
MPC_KM = 3.085677581491367e19


def params(theta, mass, vacuum, accuracy, lmax=1000):
    p = camb.set_params(H0=H0, ombh2=.02237, omch2=.12, mnu=.06, tau=.0544, omk=0.,
                        As=2.10055e-9, ns=.9649)
    if theta is not None:
        p.DarkEnergy = camb.dark_energy.EarlyQuintessence()
        p.DarkEnergy.set_params(n=1, f=1, m=mass/MPL_EV, theta_i=theta, use_zc=False)
        p.DarkEnergy.frac_lambda0 = vacuum
        p.DarkEnergy.npoints = 6000 if accuracy > 1 else 5000
        p.DarkEnergy.min_steps_per_osc = 24 if accuracy > 1 else 12
    p.set_accuracy(AccuracyBoost=accuracy,lAccuracyBoost=accuracy,lSampleBoost=accuracy)
    p.set_for_lmax(lmax, lens_potential_accuracy=1)
    p.set_matter_power(redshifts=[0.,7.7], kmax=.15,silent=True)
    return p


def run(theta, mass, accuracy, baseline):
    omde = baseline.get_Omega("de")
    mu = mass/(H0/MPC_KM*HBAR_EV_S)
    n = np.linspace(-np.log(3.e6),0.,5001)
    z = np.expm1(-n)
    base_e2 = CubicSpline(n,(baseline.hubble_parameter(z)/H0)**2)

    def offset(vacuum):
        result = camb.get_background(params(theta,mass,vacuum,accuracy), no_thermo=True)
        return result.hubble_parameter(0.)/H0-1.
    vacuum = brentq(offset,.96,1.,xtol=1e-11)
    fit = camb.get_results(params(theta,mass,vacuum,accuracy))
    zero_fit = camb.get_results(params(0.,mass,1.,accuracy))

    def e2(x,state):
        phi,momentum = state
        return (base_e2(x)+(vacuum-1.)*omde+
                (momentum**2/2+2*mu**2*np.sin(phi/2)**2)/3)
    def rhs(x,state):
        phi,momentum = state
        hubble = np.sqrt(e2(x,state))
        return momentum/hubble,-3*momentum-mu**2*np.sin(phi)/hubble

    # Compare interpolation knots with independent numerical integration.
    trajectory = solve_ivp(rhs,(n[0],0.),(theta,0.),t_eval=n,method="DOP853",
                           rtol=1e-9,atol=1e-12,max_step=.02)
    assert trajectory.success
    witness = np.sqrt(e2(n,trajectory.y))
    h_max = float(np.max(abs(fit.hubble_parameter(z)/H0/witness-1.)))
    c0 = baseline.get_lensed_scalar_cls(1000)
    c1 = fit.get_lensed_scalar_cls(1000)
    c_zero = zero_fit.get_lensed_scalar_cls(1000)
    ell = np.arange(30,1001)
    delta = c1[ell,:2]/c0[ell,:2]-1.
    zero = c_zero[ell,:2]/c0[ell,:2]-1.
    pk0 = baseline.get_matter_power_interpolator(nonlinear=False,hubble_units=False,k_hunit=False)
    pk1 = fit.get_matter_power_interpolator(nonlinear=False,hubble_units=False,k_hunit=False)
    test_k = K[K>=.001]
    matter = pk1.P([0.,7.7],test_k)/pk0.P([0.,7.7],test_k)-1.
    assert h_max < 3e-5
    assert np.max(abs(zero)) < 3e-7
    assert abs(fit.hubble_parameter(0.)-H0) < 1e-6
    record = {"accuracy":accuracy,"vacuum_fraction":vacuum,"recovered_h0":float(fit.hubble_parameter(0.)),
            "max_fractional_expansion_disagreement":h_max,
            "ell_range":[30,1000],"max_absolute_tt_ee_relative_change":np.max(abs(delta),axis=0).tolist(),
            "zero_amplitude_max_absolute_tt_ee_residual":np.max(abs(zero),axis=0).tolist(),
            "matter_power_k_mpc_inverse":test_k.tolist(),
            "matter_power_redshift":[0.,7.7],"relative_matter_power_change":matter.tolist()}
    return record, ell, delta


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--figure")
    args = ap.parse_args()
    accuracies = (1.,1.35)
    controls = {a:camb.get_results(params(None,0.,1.,a)) for a in accuracies}
    records, curves = [], []
    with np.load("draws.npz") as data:
        for draw in (78555,91551):
            row = int(np.flatnonzero(data["ids"]==draw)[0])
            angle,mass = data["angle"][row],10**data["log_mass"][row]
            runs = [run(angle,mass,a,controls[a]) for a in accuracies]
            lower, refined = (r[0] for r in runs)
            for field in ("max_absolute_tt_ee_relative_change","relative_matter_power_change"):
                assert np.max(abs(np.asarray(lower[field])-refined[field])) < 1e-4
            records.append({"draw_id":draw,"results":[r[0] for r in runs]})
            curves.append((draw,*runs[1][1:]))
    if args.figure:
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(2,1,figsize=(8,5),sharex=True,layout="constrained")
        for draw,ell,delta in curves:
            for col,ax in enumerate(axes):
                ax.plot(ell,100*delta[:,col],label=f"Draw {draw}",lw=1.3)
        for label,ax in zip(("TT","EE"),axes,strict=True):
            ax.axhline(0,color="black",alpha=.25,lw=.8)
            ax.set_ylabel(f"{label} change [%]")
        axes[0].set_title("Coupled ALP pilot relative to flat ΛCDM")
        axes[0].legend(frameon=False)
        axes[1].set_xlabel(r"Multipole $\ell$")
        fig.savefig(args.figure,dpi=175)
    print(json.dumps({"draws":records},indent=2))


if __name__ == "__main__":
    main()
