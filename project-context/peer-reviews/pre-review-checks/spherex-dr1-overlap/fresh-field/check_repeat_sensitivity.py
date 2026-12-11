"""Descriptive leave-one-target-out diagnostics on archived repeat residuals."""

from collections import Counter
import hashlib
import json
from math import isclose, sqrt
from statistics import mean, median
from pathlib import Path


def summarize(rows):
    values = [row["standardized_later_minus_earlier"] for row in rows]
    return {"pairs": len(values), "rms": sqrt(mean(value * value for value in values)),
            "median": median(values), "abs_above_two": sum(abs(value) > 2 for value in values)}


def analyze(archive, minimum_overlap, archive_key):
    groups = {
        target["targetid"]: [
            row for row in target["pairs"]
            if row["standardized_later_minus_earlier"] is not None
            and row["overlap"] >= minimum_overlap
        ]
        for target in archive["targets"]
    }
    all_rows = [row for group in groups.values() for row in group]
    pooled = summarize(all_rows)
    published = archive["pooled"][archive_key]
    assert pooled["pairs"] == published["pairs"]
    assert isclose(pooled["rms"], published["rms"], rel_tol=1e-14)
    assert isclose(pooled["median"], published["median"], rel_tol=1e-14)
    assert pooled["abs_above_two"] == published["abs_beyond"]["2"]
    exposure_counts = Counter(row[key] for row in all_rows for key in ("earlier", "later"))
    return {
        "pooled": pooled,
        "per_target": {target: summarize(rows) for target, rows in groups.items()},
        "leave_one_target_out": {
            omitted: summarize([row for target, rows in groups.items() if omitted != target for row in rows])
            for omitted in groups
        },
        "distinct_exposures": len(exposure_counts),
        "reused_exposures": sum(count > 1 for count in exposure_counts.values()),
        "pairs_without_reused_exposures": summarize([
            row for row in all_rows
            if exposure_counts[row["earlier"]] == exposure_counts[row["later"]] == 1
        ]),
    }


raw = Path(__file__).with_name("repeat-results.json").read_bytes()
archive = json.loads(raw)
result = {
    "archive_sha256": hashlib.sha256(raw).hexdigest(),
    "nominal": analyze(archive, 0, "nominal"),
    "tight_geometry": analyze(archive, 0.90, "tight_geometry"),
}
print(json.dumps(result, indent=2))
