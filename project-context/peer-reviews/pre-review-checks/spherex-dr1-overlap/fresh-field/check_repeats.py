"""Freeze geometry-only repeats and score archived development photometry."""
from collections import Counter
import hashlib
from itertools import combinations
import json
from math import hypot, isfinite, sqrt
from pathlib import Path
from statistics import median

from astropy.io import ascii

from assess_spectra import ROOT, SOURCE_ONLY

MIN_GAP_DAYS = 0.02
MIN_OVERLAP = 0.70
TIGHT_OVERLAP = 0.90
PLAN_PATH = ROOT / "repeat-plan.json"


def candidate_pairs(table):
    geometry = []
    for row in table["data_collection", "deep_flg", "det_id", "mjd", "lambda",
                     "lambda_width", "obs_publisher_did"]:
        if row["data_collection"] != "dr1" or row["deep_flg"] != "false":
            continue
        center = float(row["lambda"])
        width = float(row["lambda_width"])
        time = float(row["mjd"])
        if not all(map(isfinite, (center, width, time))) or width <= 0:
            raise ValueError("Invalid matching metadata")
        geometry.append((str(row["obs_publisher_did"]), int(row["det_id"]), time, center, width))
    if len({entry[0] for entry in geometry}) != len(geometry):
        raise ValueError("Duplicate DR1 publisher identifiers")
    candidates = []
    for a, b in combinations(sorted(geometry), 2):
        left_id, detector, left_time, left_center, left_width = a
        right_id, right_detector, right_time, right_center, right_width = b
        gap = abs(right_time - left_time)
        if detector != right_detector or gap < MIN_GAP_DAYS:
            continue
        left_low, left_high = left_center - left_width / 2, left_center + left_width / 2
        right_low, right_high = right_center - right_width / 2, right_center + right_width / 2
        intersection = min(left_high, right_high) - max(left_low, right_low)
        overlap = intersection / (left_width + right_width - intersection)
        if overlap >= MIN_OVERLAP:
            candidates.append((-overlap, abs(right_center - left_center), left_id, right_id,
                               detector, gap, left_time <= right_time))
    return sorted(candidates)


def plan_pairs(candidates):
    selected = []
    used = set()
    for neg_overlap, distance, left_id, right_id, detector, gap, left_first in candidates:
        if used.intersection((left_id, right_id)):
            continue
        used.update((left_id, right_id))
        earlier, later = (left_id, right_id) if left_first else (right_id, left_id)
        selected.append({"earlier": earlier, "later": later, "detector": detector,
                         "overlap": -neg_overlap, "center_gap_um": distance, "gap_days": gap})
    return {"eligible_edges": len(candidates), "selected": selected}


def overlap_coverage(candidates, selected):
    detectors = {}
    for detector in range(1, 7):
        tight = [edge[2:4] for edge in candidates if edge[4] == detector and -edge[0] >= TIGHT_OVERLAP]
        loose = [edge[2:4] for edge in candidates if edge[4] == detector and -edge[0] < TIGHT_OVERLAP]
        witness = next(
            ({"tight": first, "loose": second}
             for first in tight for second in loose if len(set(first + second)) == 4),
            None,
        )
        frozen = [pair for pair in selected if pair["detector"] == detector]
        frozen_tight = sum(pair["overlap"] >= TIGHT_OVERLAP for pair in frozen)
        detectors[str(detector)] = {
            "tight_edges": len(tight),
            "loose_edges": len(loose),
            "one_disjoint_pair_per_range": witness,
            "frozen_tight_pairs": frozen_tight,
            "frozen_loose_pairs": len(frozen) - frozen_tight,
        }
    return detectors


def stats(values):
    return {
        "pairs": len(values),
        "rms": sqrt(sum(v * v for v in values) / len(values)) if values else None,
        "median": median(values) if values else None,
        "abs_beyond": {str(n): sum(abs(v) > n for v in values) for n in (1, 2, 3)},
    }


def flux_tuple(row):
    flux, error, flag = row["flux"], row["flux_err"], row["flags"]
    if any(getattr(value, "mask", False) for value in (flux, error, flag)):
        return None
    if isfinite(flux) and isfinite(error) and error > 0 and flag in (0, SOURCE_ONLY):
        return float(flux), float(error)
    return None


def score(plan, table):
    rows = {str(row["obs_publisher_did"]): row for row in table}
    pairs = []
    for pair in plan["selected"]:
        earlier, later = (flux_tuple(rows[pair[key]]) for key in ("earlier", "later"))
        residual = None if earlier is None or later is None else (
            (later[0] - earlier[0]) / hypot(earlier[1], later[1])
        )
        pairs.append({**pair, "standardized_later_minus_earlier": residual})
    return pairs


def summarize(pairs):
    usable = [(pair["overlap"], pair["standardized_later_minus_earlier"])
              for pair in pairs if pair["standardized_later_minus_earlier"] is not None]
    return {"selected": len(pairs), "mask_rejected": len(pairs) - len(usable),
            "nominal": stats([value for _, value in usable]),
            "tight_geometry": stats([value for overlap, value in usable if overlap >= TIGHT_OVERLAP])}


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "score", "overlap-coverage"))
    args = parser.parse_args()
    recorded = json.loads((ROOT / "results.json").read_text())["results"]
    if len(recorded) != 4 or {entry["tile"] for entry in recorded} != {20714, 24634}:
        raise ValueError("Expected only the four frozen development spectra")
    tables, proposed, coverage = {}, [], []
    for entry in recorded:
        path = ROOT / "official-download" / entry["path"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Changed published spectrum {path.name}")
        table = ascii.read(path, format="ipac")
        tables[entry["targetid"]] = table
        identity = {key: entry[key] for key in ("targetid", "tile", "sha256")}
        candidates = candidate_pairs(table)
        geometry = plan_pairs(candidates)
        proposed.append(identity | geometry)
        if args.phase == "overlap-coverage":
            coverage.append(identity | {"by_detector": overlap_coverage(candidates, geometry["selected"])})
    if args.phase == "freeze":
        print(json.dumps(proposed, indent=2))
        return
    if json.loads(PLAN_PATH.read_text()) != proposed:
        raise ValueError("Current pairing differs from frozen plan")
    if args.phase == "overlap-coverage":
        print(json.dumps(coverage, indent=2))
        return
    results = []
    exposures = Counter()
    for plan in proposed:
        pairs = score(plan, tables[plan["targetid"]])
        for pair in pairs:
            if pair["standardized_later_minus_earlier"] is not None:
                exposures.update((pair["earlier"], pair["later"]))
        results.append({"targetid": plan["targetid"], "tile": plan["tile"],
                        "summary": summarize(pairs),
                        "by_detector": {str(d): summarize([pair for pair in pairs if pair["detector"] == d])
                                        for d in range(1, 7)},
                        "pairs": pairs})
    pooled = summarize([pair for result in results for pair in result["pairs"]])
    print(json.dumps({"pooled": pooled, "usable_unique_exposures": len(exposures),
                      "exposures_reused_across_targets": sum(n > 1 for n in exposures.values()),
                      "targets": results}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
