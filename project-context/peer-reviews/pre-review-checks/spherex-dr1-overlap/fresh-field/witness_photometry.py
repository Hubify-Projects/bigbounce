"""Freeze and test repeat photometry for the new development geometry witnesses."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from math import hypot, isclose
from pathlib import Path
import sys
from urllib.parse import urlencode, urlsplit

import numpy as np
from astropy import log
from astropy.io import fits

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / "repeat"), str(ROOT.parent / "neighbor-response")]
from detector_pilot import HOST, MAX_BYTES, obtain
from measure import measure, overlap

PLAN = ROOT / "overlap-witness-cutout-plan.json"


def freeze():
    source = ROOT / "repeat-overlap-expansion-results.json"
    data = json.loads(source.read_text())
    rows = {}
    for exposure in data["sources"]:
        for position in exposure["positions"]:
            if position["status"] != "inside":
                continue
            rows[position["targetid"], position["publisher_did"]] = {
                **position, "parent_url": exposure["url"], "midpoint_mjd": exposure["midpoint_mjd"]}
    pairs, exposures = [], []
    for target in data["summary"]:
        for detector, values in target["by_detector"].items():
            witness = values["one_disjoint_pair_per_range"]
            if witness is None:
                continue
            for band in ("tight", "loose"):
                ordered = sorted([rows[target["targetid"], did] for did in witness[band]],
                                 key=lambda row: (row["midpoint_mjd"], row["publisher_did"]))
                files = []
                for index, pos in enumerate(ordered):
                    url = urlsplit(pos["parent_url"])
                    if (url.scheme, url.netloc) != ("https", HOST) or not url.path.startswith(
                            "/ibe/data/spherex/dr1/") or not url.path.endswith(".fits") or url.query or url.fragment:
                        raise ValueError("Unexpected archive parent URL")
                    filename = f"{target['targetid']}-D{detector}-{band}-{index}.fits"
                    fields = urlencode({"center": ",".join(map(str, pos["position_deg"])), "size": 0.02})
                    exposures.append({**pos, "filename": filename, "url": f"{url.geturl()}?{fields}"})
                    files.append(filename)
                pairs.append({"tile": target["tile"], "targetid": target["targetid"], "detector": int(detector),
                              "band": band, "filenames": files})
    if len(exposures) != 12 or len({item["url"] for item in exposures}) != 12:
        raise ValueError("Expected twelve unique development exposure cutouts")
    return {"input_sha256": sha256(source.read_bytes()).hexdigest(), "byte_cap": 12 * MAX_BYTES,
            "pairs": pairs, "exposures": exposures}


def fetch(plan, directory):
    directory.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda item: obtain(item, directory), plan["exposures"]))


def score(plan, received, directory):
    if [{key: row[key] for key in item} for row, item in zip(received, plan["exposures"], strict=True)] != plan["exposures"]:
        raise ValueError("Cutout receipt does not match the frozen plan")
    if sum(item["bytes"] for item in received) > plan["byte_cap"]:
        raise ValueError("Cutout cohort exceeds the frozen byte cap")
    measurements = {}
    for item in received:
        path = directory / item["filename"]
        if sha256(path.read_bytes()).hexdigest() != item["fits_sha256"]:
            raise ValueError("Cutout bytes do not match")
        if fits.getheader(path, "IMAGE").get("DETECTOR") != item["detector"]:
            raise ValueError("Cutout detector does not match")
        fit = measure(path, item)
        for key in ("wavelength_um", "bandwidth_um", "midpoint_mjd"):
            if not isclose(fit[key], item[key], rel_tol=0, abs_tol=1e-7):
                raise ValueError(f"{key} in cutout differs from the header plan")
        if not np.allclose(fit["parent_x_y"], item["parent_x_y"], rtol=0, atol=1e-5):
            raise ValueError("Cutout position differs from the header plan")
        measurements[item["filename"]] = fit
    comparisons = []
    for pair in plan["pairs"]:
        earlier, later = (measurements[key] for key in pair["filenames"])
        fraction = overlap(earlier, later)
        separation = later["midpoint_mjd"] - earlier["midpoint_mjd"]
        if fraction < 0.70 or separation < 0.02 or (fraction >= 0.90) != (pair["band"] == "tight"):
            raise ValueError("Pair no longer matches its frozen overlap range")
        result = {**pair, "overlap": fraction, "separation_days": separation,
                  "both_fit": earlier["fit_status"] == later["fit_status"] == "fit"}
        if result["both_fit"]:
            difference = later["amplitude"] - earlier["amplitude"]
            sigma = hypot(earlier["diagonal_sigma"], later["diagonal_sigma"])
            result.update(difference=difference, diagonal_sigma=sigma, standardized_difference=difference / sigma)
        comparisons.append(result)
    return {"payload_bytes": sum(item["bytes"] for item in received),
            "fits": list(measurements.values()), "pairs": comparisons}


if __name__ == "__main__":
    log.setLevel("WARNING")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "fetch", "score"))
    parser.add_argument("directory", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "freeze":
        result = freeze()
    else:
        plan = json.loads(PLAN.read_text())
        if args.action == "fetch":
            result = fetch(plan, args.directory)
        else:
            received = json.loads((args.directory / "downloads.json").read_text())
            result = score(plan, received, args.directory)
    print(json.dumps(result, indent=2, allow_nan=False))
