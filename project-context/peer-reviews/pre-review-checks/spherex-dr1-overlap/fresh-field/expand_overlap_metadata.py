"""Screen the next development targets using bounded SPHEREx FITS metadata."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

from astropy.table import Table

from check_repeats import candidate_pairs, overlap_coverage
from freeze_fields import Footprints

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "repeat"))
from range_wcs import LIMIT, lookup_many

STAGES = {
    1: (3, {20714: {2, 3, 5, 6}, 24634: {1}}),
    2: (4, {20714: {3, 6}}),
}


def canonical(value):
    return json.dumps(value, indent=2, allow_nan=False) + "\n"


def freeze(footprint_dir, stage):
    rank, detectors = STAGES[stage]
    fields = json.loads((ROOT / "frozen-fields.json").read_text())["fields"]
    targets, jobs = [], []
    for field in sorted(fields, key=lambda item: item["tile"]):
        tile = field["tile"]
        if field["role"] != "development" or tile not in detectors:
            continue
        target = field["roster"][rank - 1]
        targetid = target["targetid"]
        data = (footprint_dir / f"{targetid}.html").read_bytes()
        if sha256(data).hexdigest() != target["sia_sha256"]:
            raise ValueError(f"Changed footprint data for {targetid}")
        parser = Footprints()
        parser.feed(data.decode())
        columns, *rows = parser.rows
        targets.append({"tile": tile, "targetid": targetid, "rank": rank, "sia_sha256": target["sia_sha256"],
                        "detectors": sorted(detectors[tile])})
        bands = {f"SPHEREx-D{number}" for number in detectors[tile]}
        for row in rows:
            entry = dict(zip(columns, row, strict=True))
            if entry["obs_collection"] != "spherex_dr1":
                raise ValueError("Unexpected archive collection")
            label = entry["energy_bandpassname"]
            if label not in bands:
                continue
            jobs.append({"tile": tile, "targetid": targetid, "detector": int(label[-1]),
                         "position_deg": [float(target["ra"]), float(target["dec"])],
                         "publisher_did": entry["obs_publisher_did"], "url": entry["access_url"]})
    if len(targets) != len(detectors) or not (0 < len(jobs) <= {1: 200, 2: 90}[stage]):
        raise ValueError("The freeze exceeds the planned target count or exposure cap")
    if len({(job["targetid"], job["publisher_did"]) for job in jobs}) != len(jobs):
        raise ValueError("Duplicate exposure/target combination")
    return {"targets": targets, "max_bytes": LIMIT * len(jobs),
            "jobs": sorted(jobs, key=lambda job: (job["tile"], job["detector"], job["publisher_did"]))}


def screen(plan, cache, offline=False):
    cache.mkdir(exist_ok=True, parents=True)

    def get(job):
        identity = sha256(canonical(job).encode()).hexdigest()
        path = cache / f"{identity}.json"
        if path.exists():
            return json.loads(path.read_text())
        if offline:
            return {"failed": job, "error": "Archived header receipt unavailable"}
        fields = {key: value for key, value in job.items() if key != "url"}
        try:
            result = lookup_many(job["url"], [fields])
        except (OSError, ValueError, AssertionError) as error:
            return {"failed": job, "error": str(error)}
        path.write_text(canonical(result))
        return result

    with ThreadPoolExecutor(max_workers=5) as workers:
        results = list(workers.map(get, plan["jobs"]))
    return summarize(plan, results)


def summarize(plan, results):
    failed = [row for row in results if "failed" in row]
    successes = [row for row in results if "failed" not in row]
    recorded_jobs = [entry["failed"] for entry in failed]
    for record in successes:
        for point in record["positions"]:
            recorded_jobs.append({key: point[key] for key in (
                "tile", "targetid", "detector", "position_deg", "publisher_did",
            )} | {"url": record["url"]})
    recorded = sorted(json.dumps(row, sort_keys=True) for row in recorded_jobs)
    expected = sorted(json.dumps(row, sort_keys=True) for row in plan["jobs"])
    if recorded != expected:
        raise ValueError("Archived positions do not match the frozen plan")
    summaries = []
    for target in plan["targets"]:
        data = []
        for record in successes:
            point = record["positions"][0]
            if point["targetid"] != target["targetid"] or point["status"] != "inside":
                continue
            data.append(("dr1", "false", point["detector"], record["midpoint_mjd"],
                         point["wavelength_um"], point["bandwidth_um"], point["publisher_did"]))
        table = Table(rows=data, names=("data_collection", "deep_flg", "det_id", "mjd", "lambda",
                                       "lambda_width", "obs_publisher_did"),
                      dtype=("U3", "U5", "i4", "f8", "f8", "f8", "U100"))
        detectors = overlap_coverage(candidate_pairs(table), [])
        summaries.append({
            **target, "inside_rows": len(data),
            "by_detector": {
                str(number): {key: value for key, value in detectors[str(number)].items()
                              if not key.startswith("frozen_")}
                for number in target["detectors"]
            },
        })
    return {"requested": len(plan["jobs"]), "received": len(successes), "failed": failed,
            "payload_bytes_on_success": sum(row["payload_bytes"] for row in successes),
            "full_bytes_on_success": sum(row["full_bytes"] for row in successes),
            "summary": summaries, "sources": successes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "screen", "replay", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stage", choices=STAGES, type=int, default=1)
    args = parser.parse_args()
    suffix = "" if args.stage == 1 else "-stage2"
    plan_path = ROOT / f"repeat-overlap-expansion{suffix}-plan.json"
    if args.action == "freeze":
        result = freeze(args.directory, args.stage)
    elif args.action == "verify":
        saved = json.loads(args.directory.read_text())
        result = summarize(json.loads(plan_path.read_text()), saved["sources"] + saved["failed"])
        if json.loads(canonical(result)) != saved:
            raise ValueError("Archived geometry or transfer counts changed")
    else:
        result = screen(json.loads(plan_path.read_text()), args.directory, offline=args.action == "replay")
    print(canonical(result), end="")
