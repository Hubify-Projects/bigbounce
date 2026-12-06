"""Native coupled quintessence spectra with matched constant/evolving rotation."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

import camb
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from coupled_pilot import params
from solve import ALPHA, H0


def analytic_rotate(spectra, degrees):
    result = spectra.copy()
    ee, bb, te = spectra[:,1], spectra[:,2], spectra[:,3]
    c, s = np.cos(2*np.deg2rad(degrees)), np.sin(2*np.deg2rad(degrees))
    result[:,1] = c*c*ee+s*s*bb
    result[:,2] = s*s*ee+c*c*bb
    result[:,3] = c*te
    result[:,4] = c*s*(ee-bb)
    result[:,5] = s*te
    return result


def model_spectra(settings, lmax):
    r = camb.get_results(settings)
    return r.get_birefringence_cls(lmax,CMB_unit="muK",lensed=True)


def flat_settings(theta,mass,hubble,lmax,accuracy):
    def configured(vacuum):
        settings = params(theta,mass,vacuum,accuracy,lmax)
        if hubble != H0:
            settings.set_cosmology(H0=hubble,ombh2=.02237,omch2=.12,mnu=.06,tau=.0544,omk=0.)
        return settings

    def h0_residual(vacuum):
        return camb.get_background(configured(vacuum),no_thermo=True).hubble_parameter(0.)/hubble-1.

    vacuum = 1. if theta is None else brentq(h0_residual,.95,1.,xtol=1e-11)
    return configured(vacuum), vacuum


def paired(job,lmax,accuracy,signed_checks):
    draw,theta,log_mass,coupling,hubble = job
    settings,vacuum = flat_settings(theta,10**log_mass,hubble,lmax,accuracy)
    bg = camb.get_background(settings)
    assert abs(bg.hubble_parameter(0)-hubble)<1e-6
    scalar = bg.Params.DarkEnergy
    a, phi = np.array(scalar.sampled_a), np.array(scalar.phi_a)
    assert np.isfinite(a).all() and np.isfinite(phi).all() and np.all(np.diff(a)>0)
    assert a[-1] == 1. and abs(phi[0]-theta)<1e-13
    z = (1/a-1)[::-1]
    beta = np.rad2deg(ALPHA*coupling*(phi[::-1]-phi[-1])/(4*np.pi))
    assert z[0] == beta[0] == 0 and np.all(np.diff(z)>0) and z[-1]>5000
    rec_window = np.linspace(950.,1250.,3001)
    visibility = bg.get_background_redshift_evolution(rec_window,["visibility"])["visibility"]
    peak = float(rec_window[np.argmax(visibility)])
    assert 1050 < peak < 1125
    interp = CubicSpline(z,beta,bc_type="natural")
    pivot = float(interp(peak))
    assert .19 < pivot < .36

    zero = model_spectra(settings,lmax)
    assert np.max(abs(zero[:,4:])) < 1e-12
    constant = analytic_rotate(zero,pivot)
    checks = {}
    if draw in signed_checks:
        for angle in (-pivot,pivot):
            expected = analytic_rotate(zero,angle)
            settings.birefringence_angle = angle
            native = model_spectra(settings,lmax)
            settings.set_birefringence_table([0.,7.7,peak,4000.],[angle]*4)
            table = model_spectra(settings,lmax)
            settings.set_birefringence_table()
            for name, actual in (("native",native),("table",table)):
                denominator = np.max(abs(expected[2:,:]),axis=0)
                rel = np.max(abs(actual-expected),axis=0)/denominator
                assert np.max(rel)<1e-7
                checks[f"{name}_{angle:+.8f}"] = float(np.max(rel))

    settings.birefringence_angle = 0.
    settings.set_birefringence_table(z,beta)
    evolving = model_spectra(settings,lmax)
    assert np.isfinite(evolving).all()
    record = {"draw_id":draw,"log10_mass_eV":log_mass,"vacuum_fraction":vacuum,
              "hubble":hubble,"visibility_peak_z":peak,"beta_at_fiducial_peak_deg":pivot,
              "beta_at_fixed_z_1088_8_deg":float(interp(1088.8)),
              "beta_at_z_7_7_deg":float(interp(7.7)),"native_field_nodes":len(z),
              "common_angle_max_normalized_errors":checks}
    return record, np.stack((constant,evolving,zero))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draws",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--lmax",type=int,default=8050)
    parser.add_argument("--accuracy",type=float,default=1.)
    parser.add_argument("--hubble-profiles",type=Path)
    parser.add_argument("--only",type=int,nargs="+")
    parser.add_argument("--signed-check",type=int,nargs="*",default=[91551])
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    profiled = {}
    if args.hubble_profiles:
        with args.hubble_profiles.open() as f:
            fits = json.load(f)["unrotated_h0_profiles"]
        profiled = {r["draw_id"]:float(r["h_at_minimum"]) for r in fits if r["draw_id"] is not None}
        if not args.only or set(args.only)-profiled.keys():
            raise ValueError("Select only draws with an available Hubble profile")
    with np.load(args.draws) as draw:
        jobs = [(int(i),float(theta),float(mass),float(c),profiled.get(int(i),H0)) for i,theta,mass,c in
                zip(draw["ids"],draw["angle"],draw["log_mass"],draw["coupling"],strict=True)
                if args.only is None or i in args.only]
    assert jobs and (args.only is None or len(jobs)==len(args.only))
    calculate = partial(paired,lmax=args.lmax,accuracy=args.accuracy,signed_checks=args.signed_check)
    records, spectra = [], []
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context("spawn")) as pool:
        for record, values in pool.map(calculate,jobs):
            records.append(record)
            spectra.append(values)
            print(f"{len(records)}/{len(jobs)} draw {record['draw_id']} complete",flush=True)
    report = {"lmax":args.lmax,"accuracy":args.accuracy,"records":records,
              "comparison":"Evolving/constant rotations on identical per-draw coupled sources; constant matched at coupled visibility peak."}
    (args.output/"result.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    np.savez_compressed(args.output/"spectra.npz",ids=[r["draw_id"] for r in records],
                        ell=np.arange(args.lmax+1),spectra=spectra)


if __name__ == "__main__":
    main()
