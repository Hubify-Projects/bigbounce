"""Matched polarized CAMBER transfer at the registered ALP profiles."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
import os
from pathlib import Path

import camb
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from coupled_rotation import analytic_rotate, model_spectra
from profile import CENTER, COORD, configure
from solve import ALPHA

ROOT = Path(os.environ["ALP_POLARIZATION_ROOT"])
GRID = ROOT / "alp-joint-family-scan"


def window(model, values, accuracy, lmax, lens_accuracy):
    hubble = values[0]

    def configured(vacuum):
        return configure(model, values, vacuum, accuracy, lmax)

    def mismatch(vacuum):
        return camb.get_background(configured(vacuum), no_thermo=True).hubble_parameter(0.)/hubble - 1.

    vacuum = brentq(mismatch,.9,1.,xtol=1e-11)
    settings = configured(vacuum)
    settings.set_for_lmax(lmax, lens_output_margin=1250, lens_potential_accuracy=lens_accuracy, nonlinear=True)
    settings.NonLinearModel.set_params(halofit_version="mead2016")
    bg = camb.get_background(settings)
    if abs(bg.hubble_parameter(0.) - hubble) > 1.e-6:
        raise ValueError("Background Hubble mismatch")
    field = bg.Params.DarkEnergy
    scales = np.asarray(field.sampled_a)
    angles = np.asarray(field.phi_a)
    if scales[-1] != 1. or not np.all(np.diff(scales)>0) or abs(angles[0]-model[0]) >= 1.e-12:
        raise ValueError("Native scalar table invalid")
    redshift = (1/scales-1)[::-1]
    per_coefficient = np.rad2deg(ALPHA*(angles[::-1]-angles[-1])/(4*np.pi))
    trial_redshift = np.linspace(950.,1250.,3001)
    visibility = bg.get_background_redshift_evolution(trial_redshift, ["visibility"])["visibility"]
    peak = float(trial_redshift[np.argmax(visibility)])
    return settings, redshift, per_coefficient, peak, vacuum


def nominate():
    grid = json.loads((GRID/"grid.json").read_text())
    screen = json.loads((GRID/"rotation-reference.json").read_text())["points"]
    pairs = [(j,k,row["log10_mass_eV"],p["angle_rad"])
             for j,row in enumerate(grid) for k,p in enumerate(row["points"])]
    shortlist = []
    for (j,k,mass,angle), diagnostic in zip(pairs,screen,strict=True):
        if mass != diagnostic["log10_mass_eV"] or angle != diagnostic["angle_rad"]:
            raise ValueError("Rotation reference screen order mismatch")
        if not diagnostic["overlaps_summary_band"]:
            continue
        _,z,per_coefficient,peak,_ = window((angle,10.**mass),CENTER,1.,8050,4)
        at_peak = float(CubicSpline(z,per_coefficient,bc_type="natural")(peak))
        coupling = float(np.clip(.277/at_peak,4.,60.))
        shortlist.append({"grid_key":f"m{j}-a{k}", "angle_rad":angle, "log10_mass_eV":mass,
                          "coupling":coupling, "reference_beta_deg":at_peak*coupling})
    if len(shortlist) != 5:
        raise ValueError("Expected five shortlisted points")
    Path("shortlist.json").write_text(json.dumps(shortlist,indent=2,allow_nan=False)+"\n")


def evaluate(job, accuracy, lmax, lens_accuracy):
    ident, tag, model, coupling, values, signed = job
    settings,z,per_coefficient,peak,vacuum = window(model,values,accuracy,lmax,lens_accuracy)
    beta = coupling*per_coefficient
    if z[0] != 0. or beta[0] != 0. or z[-1] < 5000 or not 1050 < peak < 1125:
        raise ValueError("Visibility or rotation table is out of bounds")
    spline = CubicSpline(z,beta,bc_type="natural")
    pivot = float(spline(peak))
    zero = model_spectra(settings,lmax)
    if np.max(abs(zero[:,4:])) >= 1.e-12:
        raise ValueError("Unrotated source has parity-odd spectra")
    constant = analytic_rotate(zero,pivot)
    checks = {}
    if signed:
        for sign in (-1,1):
            angle = sign*pivot
            expected = analytic_rotate(zero,angle)
            settings.birefringence_angle = angle
            native = model_spectra(settings,lmax)
            settings.set_birefringence_table([0.,7.7,peak,4000.],[angle]*4)
            table = model_spectra(settings,lmax)
            settings.set_birefringence_table()
            norm = np.max(np.abs(expected),axis=0)
            for key, actual in (("native",native),("table",table)):
                difference = float(np.max(np.abs(actual-expected)/norm))
                if difference >= 1.e-7:
                    raise ValueError(f"{key} constant rotation sign validation failed")
                checks[f"{key}_{sign:+d}"] = difference
    settings.birefringence_angle = 0.
    settings.set_birefringence_table(z,beta)
    evolving = model_spectra(settings,lmax)
    if not np.isfinite(evolving).all():
        raise ValueError("Nonfinite rotated spectrum")
    row = {"draw_id":ident, "tag":tag, "angle_rad":model[0], "log10_mass_eV":float(np.log10(model[1])),
           "coupling":coupling, "beta_at_fiducial_peak_deg":pivot, "beta_at_z_7_7_deg":float(spline(7.7)),
           "visibility_peak_redshift":peak, "vacuum_fraction":vacuum,
           "parameters":dict(zip(COORD,values,strict=True)), "signed_controls":checks}
    return row, np.stack((constant,evolving))


def published_coupling():
    with np.load(ROOT/"alp-linear-stress/draws.npz") as data:
        i = np.flatnonzero(data["ids"]==17751).item()
        return (float(data["angle"][i]),10.**float(data["log_mass"][i])), float(data["coupling"][i])


def model_jobs(args):
    shortlist = json.loads(Path("shortlist.json").read_text())
    drawn, coupling = published_coupling()
    if args.mode=="reference":
        for i,p in enumerate(shortlist):
            yield i,p["grid_key"],(p["angle_rad"],10.**p["log10_mass_eV"]),p["coupling"],CENTER,False
    elif args.mode=="controls":
        for i in range(2):
            profile = GRID/"profiles"/f"survey{i}-17751.json"
            row = json.loads(profile.read_text())["result"]["fits"]["with_lensing"]
            values = np.array([row["fit_parameters"][name] for name in COORD])
            yield 17751+i,f"survey{i}-17751",drawn,coupling,values,i==0 and not args.refine
    elif args.mode=="endpoints":
        for j,p in enumerate(shortlist):
            for i in range(2):
                tag = f"survey{i}-{p['grid_key']}"
                profile = GRID/"profiles"/f"{tag}.json"
                row = json.loads(profile.read_text())["result"]["fits"]["with_lensing"]
                if not row["converged"] or row["energy_peak"]["upper"] >= .01:
                    raise ValueError(f"Fitted endpoint unresolved for {tag}")
                values = np.array([row["fit_parameters"][name] for name in COORD])
                yield 50+2*j+i,tag,(p["angle_rad"],10.**p["log10_mass_eV"]),p["coupling"],values,False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("nominate","reference","controls","endpoints"))
    parser.add_argument("--workers", default=2, type=int)
    parser.add_argument("--refine", action="store_true")
    args = parser.parse_args()
    if args.mode=="nominate":
        nominate()
    else:
        accuracy,lmax,lensing = (1.3,8500,5) if args.refine else (1.,8050,4)
        output = Path(args.mode+("-refined" if args.refine else ""))
        output.mkdir(exist_ok=True)
        calculate = partial(evaluate,accuracy=accuracy,lmax=lmax,lens_accuracy=lensing)
        rows, samples = [], []
        with ProcessPoolExecutor(args.workers, mp_context=mp.get_context("spawn")) as pool:
            for row,data in pool.map(calculate,model_jobs(args)):
                print("COMPLETE",row["tag"],flush=True)
                rows.append(row)
                samples.append(data)
        (output/"result.json").write_text(json.dumps({"lmax":lmax,"accuracy":accuracy,"records":rows},
                                                      indent=2,allow_nan=False)+"\n")
        np.savez_compressed(output/"spectra.npz",ids=[row["draw_id"] for row in rows],
                            ell=np.arange(lmax+1),spectra=samples)
