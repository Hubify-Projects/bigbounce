"""Prepare matched polarization transfers as the registered gravity fits finish."""
import argparse
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import time

import numpy as np

from transfer_profiles import COORD, GRID, evaluate

ACCURACIES = {"endpoints":(1.,8050,4), "endpoints-refined":(1.3,8500,5)}
PARTS = Path("endpoint-parts")


def job_run(gravity_path, ident, tag, grid_point):
    gravity_bytes = gravity_path.read_bytes()
    fit = json.loads(gravity_bytes)["result"]["fits"]["with_lensing"]
    last = fit["trace"][-1]
    if (not fit["converged"] or fit["energy_peak"]["upper"] >= .01 or
            last["largest_step"] >= .8*last["radius"] or not last["spectator_cap_passed"]):
        return tag, False
    parameters = np.array([fit["fit_parameters"][name] for name in COORD])
    model = (grid_point["angle_rad"], 10.**grid_point["log10_mass_eV"])
    for mode, settings in ACCURACIES.items():
        path = PARTS / f"{tag}-{mode}.npz"
        fingerprint = {
            "gravity_profile_sha256":sha256(gravity_bytes).hexdigest(),
            "grid_point":grid_point, "accuracy":settings,
        }
        if path.exists():
            with np.load(path) as part:
                if json.loads(str(part["fingerprint"])) != json.loads(json.dumps(fingerprint)):
                    raise ValueError(f"Input mismatch at {path}")
            continue
        row,spectra = evaluate((ident,tag,model,grid_point["coupling"],parameters,False),*settings)
        temporary = path.with_suffix(".tmp")
        with temporary.open("wb") as handle:
            np.savez_compressed(handle, row=json.dumps(row,allow_nan=False), spectra=spectra,
                                fingerprint=json.dumps(fingerprint,allow_nan=False))
        temporary.replace(path)
    return tag, True


def concatenate(valid):
    for mode, (accuracy,lmax,_) in ACCURACIES.items():
        output = Path(mode)
        output.mkdir(exist_ok=True)
        rows,spectra = [],[]
        for tag in valid:
            with np.load(PARTS / f"{tag}-{mode}.npz") as part:
                rows.append(json.loads(str(part["row"])))
                spectra.append(part["spectra"])
        (output/"result.json").write_text(json.dumps({"lmax":lmax,"accuracy":accuracy,"records":rows},
                                                    indent=2,allow_nan=False)+"\n")
        np.savez_compressed(output/"spectra.npz",ids=[row["draw_id"] for row in rows],
                            ell=np.arange(lmax+1),spectra=spectra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=int, default=1800)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    shortlist = json.loads(Path("shortlist.json").read_text())
    roster = [(f"survey{i}-{p['grid_key']}", 50+2*j+i, p)
              for j,p in enumerate(shortlist) for i in range(2)]
    queued = dict((tag,(ident,point)) for tag,ident,point in roster)
    deadline = time.monotonic()+args.wait_seconds
    PARTS.mkdir(exist_ok=True)
    valid, skipped = set(), set()
    running = set()
    with ProcessPoolExecutor(args.workers,mp_context=mp.get_context("spawn")) as pool:
        while queued or running:
            for tag,(ident,point) in list(queued.items()):
                if len(running)>=args.workers:
                    break
                source = GRID/"profiles"/f"{tag}.json"
                if not source.exists():
                    continue
                running.add(pool.submit(job_run,source,ident,tag,point))
                del queued[tag]
            if not running:
                if time.monotonic() >= deadline:
                    break
                time.sleep(5)
                continue
            done,running = wait(running,timeout=5,return_when=FIRST_COMPLETED)
            for job in done:
                tag,eligible = job.result()
                (valid if eligible else skipped).add(tag)
                print("COMPLETE" if eligible else "UNRESOLVED GRAVITY PROFILE",tag,flush=True)
    coverage = {"profiled":[tag for tag,_,_ in roster if tag in valid],
                "unresolved":[tag for tag,_,_ in roster if tag in skipped],
                "missing":list(queued)}
    Path("endpoint-coverage.json").write_text(json.dumps(coverage,indent=2)+"\n")
    if coverage["missing"]:
        raise RuntimeError(f"Still missing gravity endpoints: {coverage['missing']}")
    if not valid:
        raise RuntimeError("No eligible fitted endpoints")
    concatenate(coverage["profiled"])


if __name__=="__main__":
    main()
