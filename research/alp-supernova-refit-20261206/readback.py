"""Tighten the Boltzmann solver at the six fitted cosmologies without refitting."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

from cobaya.likelihoods.bao.desi_dr2.desi_bao_all import desi_bao_all
import numpy as np

from profile import CMB, COORD, bao_check, predict
from refit import supernova_data
from verify import native_calibration


def evaluate(job, packages, original_data, new_data):
    row, model = job
    bao = desi_bao_all(packages_path=str(packages))
    bao_z = np.unique(bao.data["z"])
    sn_z, helio, magnitudes, whiten = supernova_data(row["survey"], original_data, new_data)
    z = np.union1d(bao_z, sn_z)
    ibao, isn = np.searchsorted(z, bao_z), np.searchsorted(z, sn_z)
    values = [row["fit_parameters"][key] for key in COORD]
    theory = predict(model, values, z, 1.45, 9100)
    bao_theory = {**theory, "dm":theory["dm"][ibao], "dh":theory["dh"][ibao]}
    modulus = 25 + 5*np.log10((1+helio)*theory["dm"][isn])
    white = whiten(magnitudes - modulus)
    constant = whiten(np.ones_like(white))
    r = white - constant*(constant@white)/(constant@constant)
    cmb = CMB(str(packages))
    cal, _ = cmb.calibrate(theory["spectra"], row["evaluations"][-1]["native_calibration"])
    native = native_calibration(cmb, theory["spectra"], cal)
    return {"survey":row["survey"], "draw_id":row["draw_id"], "accuracy":1.45, "lmax":9100,
            "CMB":native["score"], "BAO":bao_check(bao,bao_theory,bao_z)["score"], "SN":float(r@r)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("draws", "fit", "packages", "original_data", "new_data", "output"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    with np.load(args.draws) as values:
        i = int(np.flatnonzero(values["ids"]==17751).item())
        models = {None:(None,0.),17751:(float(values["angle"][i]),10**float(values["log_mass"][i]))}
    rows = json.loads(args.fit.read_text())["results"]
    jobs = [(row,models[row["draw_id"]]) for row in rows]
    run = partial(evaluate,packages=args.packages,original_data=args.original_data,new_data=args.new_data)
    with ProcessPoolExecutor(max_workers=4,mp_context=mp.get_context("spawn")) as pool:
        checked = list(pool.map(run,jobs))
    args.output.write_text(json.dumps(checked,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
