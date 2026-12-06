"""Compare CAMBER rotation histories with equal-at-recombination constant controls."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path
import time

import camb
import numpy as np

# Fiducial flat LCDM source cosmology, held fixed across all runs.
PARAMETERS = dict(H0=67.36, ombh2=.02237, omch2=.1200, mnu=.06, tau=.0544,
                  As=2.10055e-9, ns=.9649)
BANDS = {"reionization_2_20": (2, 20), "acoustic_600_1500": (600, 1500)}

def settings(lmax, accuracy):
    p = camb.set_params(**PARAMETERS)
    p.set_for_lmax(lmax, lens_potential_accuracy=1)
    p.set_accuracy(AccuracyBoost=accuracy, lAccuracyBoost=accuracy, lSampleBoost=accuracy)
    return p

def visibility_peak(p):
    background = camb.get_background(p)
    redshift = np.linspace(950, 1250, 3001)
    visibility = background.get_background_redshift_evolution(redshift, ["visibility"])["visibility"]
    return float(redshift[np.argmax(visibility)])

def spectra(p, lmax):
    prediction = camb.get_results(p)
    return (prediction.get_birefringence_cls(lmax, CMB_unit="muK", lensed=True),
            prediction.get_birefringence_cls(lmax, CMB_unit="muK", lensed=False))

def projection(signal, template, ell_min, ell_max):
    ell = np.arange(ell_min, ell_max+1)
    w = 2*ell+1
    signal, template = signal[ell], template[ell]
    denom = np.dot(w*template, template)
    scale = np.dot(w*template, signal)/denom
    difference = signal-template
    residual = signal-scale*template
    return {"scale": float(scale), "difference_rms_rel": float(np.sqrt(np.dot(w*difference, difference)/denom)),
            "shape_residual_rms_rel": float(np.sqrt(np.dot(w*residual, residual)/denom))}

def compare_pair(job, lmax, accuracy):
    draw_id, z, history, peak, mass = job
    st = time.monotonic()
    mean = float(np.interp(peak, z, history))
    control = settings(lmax, accuracy)
    control.birefringence_angle = mean
    constant, constant_unlensed = spectra(control, lmax)
    evolving = settings(lmax, accuracy)
    evolving.set_birefringence_table(z, history)
    varied, varied_unlensed = spectra(evolving, lmax)
    record = {"draw_id": draw_id, "log10_mass_eV": mass, "beta_at_fiducial_peak_deg": mean,
              "elapsed_seconds": time.monotonic()-st}
    for key, (lo, hi) in BANDS.items():
        record[key] = {mode: projection(varied[:, col], constant[:, col], lo, hi)
                       for mode, col in (("EB", 4), ("TB", 5))}
    return record, (constant, varied, constant_unlensed, varied_unlensed)

def control_check(lmax, accuracy):
    z = np.array([0., 2., 20., 100., 1000., 3000.])
    checks = {}
    raw_l, raw_u = spectra(settings(lmax, accuracy), lmax)
    assert np.max(abs(raw_l[:, 4:])) < 1e-12
    for beta in (.25, -.25):
        p = settings(lmax, accuracy)
        p.birefringence_angle = beta
        lc, uc = spectra(p, lmax)
        table = settings(lmax, accuracy)
        table.set_birefringence_table(z, np.full(len(z), beta))
        lt, ut = spectra(table, lmax)
        rad = np.deg2rad(beta)
        entry = {}
        for name, rotated, tabular, zero in (("lensed", lc, lt, raw_l), ("unlensed", uc, ut, raw_u)):
            expect = [(zero[:, 1]-zero[:, 2])*np.sin(4*rad)/2, zero[:, 3]*np.sin(2*rad)]
            entry[name] = {}
            for mode, col, template in zip(("EB", "TB"), (4, 5), expect):
                entry[name][mode] = {
                    "compared_to_uniform_rotation": projection(rotated[:, col], template, 2, 1500),
                    "constant_table_vs_constant_parameter": projection(tabular[:, col], rotated[:, col], 2, 1500),
                }
        checks[str(beta)] = entry
    return checks

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("histories", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--lmax", type=int, default=1800)
    parser.add_argument("--accuracy", type=float, default=1.)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--only", nargs="+", type=int)
    args = parser.parse_args()
    if args.lmax < max(hi for _, hi in BANDS.values()):
        parser.error("--lmax must cover both measurement bands")
    args.out.mkdir(exist_ok=True)
    start = time.monotonic()
    peak = visibility_peak(settings(args.lmax, args.accuracy))
    output = {"fiducial": PARAMETERS, "lmax": args.lmax, "accuracy": args.accuracy,
              "visibility_peak_z": peak, "bands": BANDS}
    if args.controls:
        output["controls"] = control_check(args.lmax, args.accuracy)
        (args.out/"controls.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    def included(draw_id):
        return args.only is None or draw_id in args.only
    with np.load(args.histories) as archive:
        z = archive["z"]
        jobs = [(int(draw_id), z, beta, peak, float(mass)) for draw_id, beta, mass in
                zip(archive["ids"], archive["beta_deg"], archive["log_mass"]) if included(draw_id)]
    if args.only is not None and len(jobs) != len(args.only):
        raise RuntimeError("One or more requested draws are missing or duplicated")
    spectra_records, records = [], []
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=mp.get_context("spawn")) as pool:
        worker = partial(compare_pair, lmax=args.lmax, accuracy=args.accuracy)
        for record, fitted_spectra in pool.map(worker, jobs):
            records.append(record)
            spectra_records.append(fitted_spectra)
            print(f"{len(records)}/{len(jobs)} draw {record['draw_id']} complete", flush=True)
    output["records"] = records
    output["elapsed_seconds"] = time.monotonic()-start
    (args.out/"result.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    np.savez_compressed(args.out/"spectra.npz", ids=np.array([row["draw_id"] for row in records]),
                        spectra=np.stack(spectra_records), ell=np.arange(args.lmax+1))

if __name__ == "__main__":
    main()
