"""Screen IRSA repeats by position-specific spectral metadata before fetching pixels."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
import json
from pathlib import Path
from time import monotonic

from acquire import candidates
from measure import overlap
from range_wcs import lookup_many

ROOT = Path(__file__).resolve().parent
targets = json.loads((ROOT.parent / "overlap-receipt.json").read_text())["matches"]
jobs = defaultdict(list)
for target in targets:
    for item in candidates(target):
        archive_url = item["url"].split("?")[0]
        jobs[archive_url].append({k: item[k] for k in ("targetid", "position_deg", "publisher_did", "obs_id")})
assert len(jobs) <= 50

def run(job):
    url, points = job
    record = lookup_many(url, points)
    print(f"{len(points)} positions on {url.rsplit('/',1)[-1]}: {record['payload_bytes']} bytes", flush=True)
    return record

started = monotonic()
with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(run, sorted(jobs.items())))
summary = []
for target in targets:
    target_id = target["targetid"]
    points = [dict(p, url=r["url"], midpoint_mjd=r["midpoint_mjd"]) for r in results for p in r["positions"]
              if p["targetid"] == target_id]
    inside = [p for p in points if p["status"] == "inside"]
    possible = []
    for left, right in combinations(inside, 2):
        fraction = overlap(left, right)
        separation = abs(left["midpoint_mjd"] - right["midpoint_mjd"])
        if left["publisher_did"] != right["publisher_did"] and separation >= .02 and fraction >= .70:
            possible.append((fraction, separation, left, right))
    chosen = []
    used = set()
    for fraction, separation, left, right in sorted(possible, key=lambda row: (-row[0], row[2]["url"], row[3]["url"])):
        ids = {left["publisher_did"], right["publisher_did"]}
        if used & ids:
            continue
        used |= ids
        chosen.append(dict(fraction=fraction, separation_days=separation, exposures=[left, right]))
    summary.append(dict(targetid=target_id, footprints=len(points), inside=len(inside),
                        eligible_pairs=len(possible), disjoint_pairs=len(chosen), proposed_cutouts=chosen[:2]))

receipt = dict(unique_exposures=len(results), target_exposure_positions=sum(len(x["positions"]) for x in results),
               payload_bytes=sum(x["payload_bytes"] for x in results), full_bytes=sum(x["full_bytes"] for x in results),
               wall_seconds=monotonic()-started, summary=summary, sources=results)
(ROOT / "metadata-catalog-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps({k: v for k, v in receipt.items() if k != "sources"}, indent=2))
