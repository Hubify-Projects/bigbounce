"""Refit the lowest-scoring sampled ALP history and the null without reconstruction."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path

from profile_model import fit
from scan import INPUTS
from summarize import extract


def job(tag):
    path = Path("profiles") / f"{tag}.json"
    data = path.read_bytes()
    doc = json.loads(data)
    source = doc["result"]
    seed = dict(source["fits"]["with_lensing"], draw_id=source["draw_id"])
    model = (doc["angle_rad"], doc["mass_eV"])
    replay = fit((source["survey"], seed, model), **INPUTS, rounds=7,
                 alternate=False, modes=(False,))
    return tag, {"source_sha256":sha256(data).hexdigest(), "document":doc, "replay":replay}


def score(raw, resolution):
    return sum(raw["evaluations"][resolution][name] for name in ("CMB", "BAO", "SN"))


def assess(null, alp):
    f0 = null["replay"]["fits"]["without_lensing"]
    f1 = alp["replay"]["fits"]["without_lensing"]
    for profile in (f0,f1):
        last = profile["trace"][-1]
        if (not profile["converged"] or not last["spectator_cap_passed"]
            or last["largest_step"] >= .8*last["radius"] or profile["energy_peak"]["upper"] >= .01):
            raise ValueError("No-reconstruction profile failed convergence or energy cap")
    off = score(f1,-1)-score(f0,-1)
    off_low = score(f1,0)-score(f0,0)
    reference = null["document"]["result"]["fits"]["with_lensing"]
    on = extract(alp["document"],reference)["delta_high"]
    if abs(off-off_low) >= .08:
        raise ValueError("No-reconstruction paired score changed by too much with accuracy")
    return {"survey":alp["replay"]["survey"], "paired_without_reconstruction":off,
            "paired_without_reconstruction_default":off_low, "paired_with_reconstruction":on,
            "shift_when_including_reconstruction":on-off,
            "references":{"null":null["source_sha256"],"alp":alp["source_sha256"]},
            "without_reconstruction":{"null":f0,"alp":f1}}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scan_summary",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    selection=json.loads(args.scan_summary.read_text())
    tags=[(f"survey{i}-lcdm",row["best_sampled"]["tag"]) for i,row in enumerate(selection)]
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context("spawn")) as pool:
        replays=dict(pool.map(job,(tag for pair in tags for tag in pair)))
    rows=[assess(replays[null],replays[alp]) for null,alp in tags]
    args.output.write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n")
    for row in rows:
        print(row["survey"],row["paired_without_reconstruction"],row["paired_with_reconstruction"])
