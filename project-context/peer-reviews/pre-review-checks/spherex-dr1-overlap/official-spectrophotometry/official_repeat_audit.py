"""Compare two preselected Band 1 exposure pairs using IRSA's own flux units."""
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

from astropy.table import Table
from numpy.ma import is_masked

ROOT = Path(__file__).resolve().parent
SOURCE = 1 << 21
OBS_ID = re.compile(r"\d{4}W\d{2}_\d[A-Z]_\d{4}_\d")


def exposure_id(value):
    match = OBS_ID.search(str(value))
    return match.group() if match else None


def finite(value):
    if is_masked(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def summarize(row, wavelength_column):
    flags = finite(row["flags"])
    return {
        "wavelength_um": finite(row[wavelength_column]),
        "bandwidth_um": finite(row["lambda_width"]),
        "flux_ujy": finite(row["flux"]),
        "flux_err_ujy": finite(row["flux_err"]),
        "flags": int(flags) if flags is not None and flags.is_integer() else None,
        "fit_ql": finite(row["fit_ql"]),
        "mjd": finite(row["mjd"]),
    }


def bandwidth_overlap(rows):
    limits = []
    for row in rows:
        center, width = row["wavelength_um"], row["bandwidth_um"]
        if center is None or width is None or width <= 0:
            return None
        limits.append((center - width / 2, center + width / 2))
    left, right = limits
    intersection = max(0, min(left[1], right[1]) - max(left[0], right[0]))
    union = max(left[1], right[1]) - min(left[0], right[0])
    return intersection / union


def audit(path):
    selection = json.loads((ROOT.parent / "repeat" / "paired-fit-receipt.json").read_text())
    launch = json.loads((ROOT / "irsa-official-submission.json").read_text())
    target = launch["development_target"]
    table = Table.read(path, format={"csv": "ascii.csv", "tbl": "ascii.ipac"}.get(path.suffix[1:]))
    wavelength_column = "lambda" if "lambda" in table.colnames else "wavelength"
    matches = {}
    for row in table:
        if str(row["data_collection"]).lower() != "dr1" or str(row["det_id"]).upper() not in {"1", "D1"}:
            continue
        publisher = str(row["obs_publisher_did"])
        if publisher:
            matches.setdefault(publisher, []).append(summarize(row, wavelength_column))

    published_ids = {row["url"]:row["publisher_did"] for row in selection["result"] if row["targetid"] == target}
    pairs = []
    for pair in selection["comparisons"]:
        if pair["targetid"] != target:
            continue
        exposures = [exposure_id(url) for url in pair["urls"]]
        rows = [matches.get(published_ids[url], []) for url in pair["urls"]]
        report = {"exposures": exposures, "matched_rows": rows}
        if all(len(candidates) == 1 for candidates in rows):
            first, second = (candidates[0] for candidates in rows)
            nominal = all(row["flags"] in (0, SOURCE) and row["flux_ujy"] is not None
                          and row["flux_err_ujy"] is not None and row["flux_err_ujy"] > 0
                          for row in (first, second))
            overlap = bandwidth_overlap((first, second))
            report["nominal"] = nominal
            report["bandwidth_overlap"] = overlap
            if nominal and overlap is not None and overlap >= 0.70:
                delta = second["flux_ujy"] - first["flux_ujy"]
                diagonal = math.hypot(first["flux_err_ujy"], second["flux_err_ujy"])
                report["delta_ujy"] = delta
                report["diagonal_sigma_ujy"] = diagonal
                report["standardized_difference"] = delta / diagonal
        pairs.append(report)
    assert len(pairs) == 2
    return {
        "targetid": target,
        "source_file": path.name,
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
        "provider_rows": len(table),
        "preselected_pairs": pairs,
    }


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2, allow_nan=False))
