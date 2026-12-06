"""Run or resume the registered joint mass and initial angle scan."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
import json
import multiprocessing as mp
import os
from pathlib import Path

import numpy as np

from design import ANGLE_FRACTIONS
from predict_supernova import sha256
from profile_model import fit

BASE = Path(os.environ["ALP_FAMILY_INPUTS"])
PARENT = BASE / "alp-lensing-joint-refit"
INPUTS = {
    "packages": str(BASE / "act-cmb-radiation/packages"),
    "original_data": BASE / "alp-corrected-pantheon/data",
    "new_data": BASE / "alp-supernova-refit/data",
    "lens_path": BASE / "alp-lensing-prediction/likelihood-data/v1.2",
}


def jobs(grid, archive, draws):
    surveys = [item["survey"] for item in archive["results"] if item["draw_id"] is None]
    sources = {(item["survey"], item["draw_id"]): item["fits"]["with_lensing"]
               for item in archive["results"]}
    with np.load(draws) as values:
        index = np.flatnonzero(values["ids"] == 17751).item()
        selected = (float(values["angle"][index]), 10. ** float(values["log_mass"][index]))
    for i, survey in enumerate(surveys):
        for tag, model, draw in (("lcdm",(None,0.),None), ("17751",selected,17751)):
            yield f"survey{i}-{tag}", survey, sources[survey, draw], model, draw
    for j, mass in enumerate(grid):
        for k, point in enumerate(mass["points"]):
            assert point["angle_fraction"] == ANGLE_FRACTIONS[k]
            model = (point["angle_rad"], 10.**mass["log10_mass_eV"])
            for i, survey in enumerate(surveys):
                yield f"survey{i}-m{j}-a{k}", survey, sources[survey,None], model, f"m{j}-a{k}"


def run_one(job, output, fingerprint, alternate):
    tag, survey, seed, model, label = job
    dest = output / f"{tag}.json"
    if dest.exists():
        archived = json.loads(dest.read_text())
        if archived["fingerprint"] != fingerprint or archived["alternate_start"] != alternate:
            raise RuntimeError(f"Refusing to mix inputs in {dest}")
        return tag, archived["result"]["fits"]["with_lensing"]["converged"]
    row = {"draw_id": label, "fit_parameters": seed["fit_parameters"], "evaluations": seed["evaluations"]}
    result = fit((survey,row,model), **INPUTS, rounds=7, alternate=alternate, modes=(True,))
    payload = {"id":tag, "fingerprint":fingerprint, "alternate_start":alternate,
               "angle_rad":model[0], "mass_eV":model[1], "result":result}
    temporary = dest.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    temporary.replace(dest)
    return tag, result["fits"]["with_lensing"]["converged"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--alternate", nargs="+", metavar="RUN_ID")
    args = parser.parse_args()
    grid_path = Path("grid.json")
    parent_path = PARENT / "joint-results.json"
    draws = BASE / "alp-linear-stress/draws.npz"
    sources = [grid_path, parent_path, draws, Path("profile_model.py"), Path("energy.py"),
               Path("PROTOCOL.md"), Path("scan.py"), PARENT / "lensing_theory.py"]
    fingerprint = {path.name: sha256(path) for path in sources}
    roster = list(jobs(json.loads(grid_path.read_text()), json.loads(parent_path.read_text()), draws))
    if args.alternate:
        keys = set(args.alternate)
        roster = [job for job in roster if job[0] in keys]
        if len(roster) != len(keys):
            raise ValueError("Unknown run ID for alternate start")
    output = Path("alternate" if args.alternate else "profiles")
    output.mkdir(exist_ok=True)
    runner = partial(run_one, output=output, fingerprint=fingerprint, alternate=bool(args.alternate))
    with ProcessPoolExecutor(args.workers, mp_context=mp.get_context("spawn")) as pool:
        futures = {pool.submit(runner, job):job[0] for job in roster}
        for future in as_completed(futures):
            tag, converged = future.result()
            print(f"COMPLETE {tag} converged={converged}", flush=True)


if __name__ == "__main__":
    main()
