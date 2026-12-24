"""Replay the fixed feasibility mask on the four requested IRSA spectra."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from astropy.coordinates import SkyCoord
from astropy.io import ascii
from astropy import units as u
import numpy as np

ROOT = Path(__file__).resolve().parent
DEVELOPMENT_TILES = (20714, 24634)
SOURCE_ONLY = 1 << 21


def read_spectrum(path, target):
    table = ascii.read(path, format="ipac")
    if not len(table):
        raise ValueError(f"Empty spectrum for {target['targetid']}")
    position = SkyCoord(float(target["ra"]), float(target["dec"]), unit="deg")
    reported = SkyCoord(table["ra"], table["dec"], unit="deg")
    if np.max(position.separation(reported).arcsec) > 0.05:
        raise ValueError(f"IRSA spectrum does not match {target['targetid']}")
    collections = np.asarray(table["data_collection"], dtype=str)
    deep = np.asarray(table["deep_flg"], dtype=str)
    if set(deep) != {"false"} or not set(collections) <= {"dr1", "qr3"}:
        raise ValueError(f"Unexpected release or deep-field data for {target['targetid']}")
    dr1 = collections == "dr1"
    if not dr1.any():
        raise ValueError(f"No DR1 wide rows for {target['targetid']}")
    detector = np.asarray(table["det_id"])
    exposures = list(map(str, table["obs_publisher_did"]))
    if len(set(exposures)) != len(exposures) or not set(detector) <= set(range(1, 7)):
        raise ValueError(f"Duplicate exposures or invalid detector for {target['targetid']}")
    flux = np.ma.asarray(table["flux"], dtype=float).filled(np.nan)
    error = np.ma.asarray(table["flux_err"], dtype=float).filled(np.nan)
    flags = np.ma.asarray(table["flags"], dtype=np.int64).filled(-1)
    if table["flux"].unit != u.uJy or table["flux_err"].unit != u.uJy:
        raise ValueError("Unexpected flux unit")
    usable = dr1 & np.isfinite(flux) & np.isfinite(error) & (error > 0) & np.isin(flags, (0, SOURCE_ONLY))
    return {
        "targetid": target["targetid"],
        "path": path.name,
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows": len(table),
        "by_collection": dict(sorted(Counter(collections.tolist()).items())),
        "dr1_rows": int(dr1.sum()),
        "usable_rows": int(usable.sum()),
        "usable_detectors": len(set(detector[usable])),
        "detectors": {
            str(d): {"rows": int((dr1 & (detector == d)).sum()), "usable": int((usable & (detector == d)).sum())}
            for d in range(1, 7)
        },
    }


def main():
    results = []
    for tile in DEVELOPMENT_TILES:
        with (ROOT / f"tile-{tile}-development.csv").open(newline="") as file:
            requested = list(csv.DictReader(file))
        if len(requested) != 2:
            raise ValueError(f"Expected two frozen development targets in {tile}")
        for target in requested:
            filename = f"tile-{tile}-{target['targetid']}.tbl"
            path = ROOT / "official-download" / filename
            result = read_spectrum(path, target) if path.exists() else {
                "targetid": target["targetid"], "status": "spectrum-table-missing"
            }
            results.append({"tile": tile, **result})
    print(json.dumps({"requested": len(results), "tables_available": sum("rows" in r for r in results),
                      "results": results}, indent=2))


if __name__ == "__main__":
    main()
