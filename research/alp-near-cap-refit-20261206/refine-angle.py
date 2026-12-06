"""Profile one prespecified near-boundary angle after the exploratory family scan."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from scan import run_one

FRACTION = 1.0025

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=True)
    grid = Path("grid.json")
    node = next(row for row in json.loads(grid.read_text()) if row["log10_mass_eV"] == -32.3)
    queue = []
    for index in range(2):
        source = Path(f"profiles/survey{index}-m3-a2.json")
        item = json.loads(source.read_text())
        parent = item["result"]["fits"]["with_lensing"]
        assert parent["converged"]
        label = f"survey{index}-m3-near-cap"
        model = (node["angle_boundary_rad"] * FRACTION, item["mass_eV"])
        fingerprint = item["fingerprint"] | {
            "seed_profile": digest(source), "refinement_script": digest(Path(__file__)),
            "reference_angle_multiplier": FRACTION, "draw_role": "post-scan local sensitivity"
        }
        queue.append(((label, item["result"]["survey"], parent, model, label), fingerprint))
    with ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn")) as pool:
        futures = [pool.submit(run_one, job, output, fingerprint, False) for job, fingerprint in queue]
        for result in as_completed(futures):
            print("COMPLETE", result.result(), flush=True)
