"""Select fixed nearby controls using catalog geometry only."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits

ROOT = Path(__file__).resolve().parent
CATALOG = "https://www.legacysurvey.org/viewer/ls-dr10/cat.fits"
TILES = (20714, 24634)
MAX_BYTES = 2_000_000


def neighbors(target):
    ra, dec = float(target["ra"]), float(target["dec"])
    # The box encloses every 57-arcsec search at the fixed fields.
    box = dict(ralo=ra-.02, rahi=ra+.02, declo=dec-.02, dechi=dec+.02)
    url = CATALOG + "?" + urlencode({key: f"{value:.9f}" for key, value in box.items()})
    path = ROOT / f"neighbors-{target['targetid']}.fits"
    if path.exists():
        data = path.read_bytes()
    else:
        with urlopen(url, timeout=25) as response:
            data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Catalog response exceeds byte cap")
    with fits.open(io.BytesIO(data), memmap=False, checksum=True) as archive:
        archive.verify("exception")
        table = archive[1].data
        primary = table[table["brick_primary"]]
        rows = [(int(r["release"]), int(r["brickid"]), int(r["objid"]),
                 float(r["ra"]), float(r["dec"])) for r in primary]
        total = len(table)
    if not rows or len({r[:3] for r in rows}) != len(rows):
        raise ValueError("Empty or duplicate primary catalog rows")
    if any(not (box["ralo"] <= r[3] <= box["rahi"] and box["declo"] <= r[4] <= box["dechi"])
           for r in rows):
        raise ValueError("Catalog positions outside requested box")
    path.write_bytes(data)
    projected = path.with_suffix(".csv")
    with projected.open("w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(("release", "brickid", "objid", "ra", "dec"))
        out.writerows(rows)
    return rows, {"rows": len(rows), "raw_rows": total, "url": url,
                  "sha256": sha256(data).hexdigest(), "bytes": len(data),
                  "projected_sha256": sha256(projected.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Replay the pinned coordinate projection")
    offline = parser.parse_args().offline
    pinned = {}
    if offline:
        pinned = {row["targetid"]: row["catalog"]
                  for row in json.loads((ROOT / "controls.json").read_text())}
    results = []
    for tile in TILES:
        with (ROOT.parent / f"tile-{tile}-development.csv").open(newline="") as file:
            targets = list(csv.DictReader(file))
        if len(targets) != 2:
            raise ValueError("Expected two fixed development targets per tile")
        for target in targets:
            origin = SkyCoord(float(target["ra"]), float(target["dec"]), unit="deg")
            if offline:
                source = pinned[target["targetid"]]
                catalog_path = ROOT / f"neighbors-{target['targetid']}.csv"
                if sha256(catalog_path.read_bytes()).hexdigest() != source["projected_sha256"]:
                    raise ValueError(f"Changed catalog projection {catalog_path.name}")
                with catalog_path.open(newline="") as file:
                    rows = [(int(r["release"]), int(r["brickid"]), int(r["objid"]),
                             float(r["ra"]), float(r["dec"])) for r in csv.DictReader(file)]
                if len(rows) != source["rows"]:
                    raise ValueError(f"Changed catalog row count {catalog_path.name}")
            else:
                rows, source = neighbors(target)
            catalog = SkyCoord([r[3] for r in rows], [r[4] for r in rows], unit="deg")
            nearest_target = float(min(origin.separation(catalog).arcsec))
            if nearest_target > 2:
                raise ValueError(f"Missing local catalog anchor for {target['targetid']}")
            trials = []
            for angle in range(0, 360, 45):
                control = origin.directional_offset_by(angle * u.deg, 45 * u.arcsec)
                nearest = float(min(control.separation(catalog).arcsec))
                trials.append({"angle_deg": angle, "ra": control.ra.deg, "dec": control.dec.deg,
                               "nearest_catalog_source_arcsec": nearest, "eligible": nearest > 12})
            results.append({"tile": tile, "targetid": target["targetid"], "catalog": source,
                            "target_anchor_arcsec": nearest_target, "trials": trials,
                            "selected": next((trial for trial in trials if trial["eligible"]), None)})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
