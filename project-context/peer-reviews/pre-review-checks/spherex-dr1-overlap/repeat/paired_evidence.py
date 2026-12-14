"""Measure the selected metadata-matched pairs without changing their ordering."""
from concurrent.futures import ThreadPoolExecutor
import json
from math import isclose
from pathlib import Path
import sys
from time import monotonic
from urllib.parse import urlencode

import numpy as np

from acquire import download
from measure import measure

ROOT = Path(__file__).resolve().parent
catalog = json.loads((ROOT / "metadata-catalog-receipt.json").read_text())
prior = json.loads((ROOT / "download-receipt.json").read_text())["downloaded"]
replay = "--replay" in sys.argv
if replay:
    prior += json.loads((ROOT / "paired-fit-receipt.json").read_text())["result"]
cached = {item["url"]: item for item in prior}
tasks = []
pairs = []
for target in catalog["summary"]:
    for index, pair in enumerate(target["proposed_cutouts"]):
        URLs = []
        for side, point in enumerate(pair["exposures"]):
            target_id = point["targetid"]
            filename = f"matched-{target_id}-{index}-{side}.fits"
            query = urlencode({"center": ",".join(map(str, point["position_deg"])), "size": 0.02})
            url = point["url"] + "?" + query
            tasks.append(dict(point, filename=filename, url=url))
            URLs.append(url)
        pairs.append(dict(pair, targetid=target["targetid"], urls=URLs))
assert len(tasks) <= 12 and len({item["url"] for item in tasks}) == len(tasks)

def run(item):
    expected = {k: item[k] for k in ("wavelength_um", "bandwidth_um", "parent_x_y", "midpoint_mjd")}
    if item["url"] in cached:
        record = dict(item, **{k: cached[item["url"]][k] for k in ("filename", "fits_sha256", "bytes")})
        fetched = 0
    else:
        if replay:
            raise ValueError("Selected cutout is absent from the replay receipt")
        record = download(item)
        fetched = record["bytes"]
    result = measure(ROOT / record["filename"], record)
    for key in ("wavelength_um", "bandwidth_um", "midpoint_mjd"):
        if not isclose(result[key], expected[key], rel_tol=0, abs_tol=1e-7):
            raise ValueError(f"{key} in cutout differs from frozen metadata for {record['filename']}")
    if not np.allclose(result["parent_x_y"], expected["parent_x_y"], rtol=0, atol=1e-5):
        raise ValueError(f"Cutout spatial position differs from frozen catalogue for {record['filename']}")
    return dict(result, new_payload_bytes=fetched)

started = monotonic()
with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(run, tasks))
by_url = {r["url"]: r for r in results}
comparisons = []
for pair in pairs:
    a, b = [by_url[url] for url in pair["urls"]]
    fit = a["fit_status"] == b["fit_status"] == "fit"
    comparison = {k: pair[k] for k in ("targetid", "urls", "fraction", "separation_days")}
    if fit:
        difference = a["amplitude"] - b["amplitude"]
        sigma = float(np.hypot(a["diagonal_sigma"], b["diagonal_sigma"]))
        comparison.update(difference=difference, diagonal_sigma=sigma, standardized_difference=difference/sigma)
    comparisons.append(comparison)
receipt = dict(result=results, comparisons=comparisons, new_payload_bytes=sum(r["new_payload_bytes"] for r in results),
               wall_seconds=monotonic()-started)
(ROOT / ("paired-fit-replay.json" if replay else "paired-fit-receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps({key:value for key,value in receipt.items() if key != "result"}, indent=2))
