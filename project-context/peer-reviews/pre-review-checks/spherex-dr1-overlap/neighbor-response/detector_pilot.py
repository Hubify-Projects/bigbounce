"""Freeze, acquire, and replay one geometry-selected cutout per detector."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from astropy.io import ascii

from measure_leakage import MAX_FRACTION, RADII, measure

ROOT = Path(__file__).resolve().parent
FIELD = ROOT.parent / "fresh-field"
TARGET = "39627887954888877"
MAX_BYTES = 4_300_000
HOST = "irsa.ipac.caltech.edu"


def plan(footprint):
    sys.path.insert(0, str(ROOT.parent / "repeat"))
    from acquire import Rows

    freeze = json.loads((FIELD / "frozen-fields.json").read_text())["fields"]
    source = next(field for field in freeze if field["tile"] == 20714)["roster"][0]
    if source["targetid"] != TARGET:
        raise ValueError("Changed first development target")
    payload = footprint.read_bytes()
    if sha256(payload).hexdigest() != source["sia_sha256"]:
        raise ValueError("Changed frozen SIA footprint")
    parser = Rows()
    parser.feed(payload.decode())
    header, *rows = parser.rows
    archive = {row["obs_publisher_did"]: row
               for row in (dict(zip(header, values, strict=True)) for values in rows)}
    if len(archive) != len(rows):
        raise ValueError("Duplicate publisher identifiers in SIA")
    spectrum = FIELD / "official-download" / f"tile-20714-{TARGET}.tbl"
    expected = next(item["sha256"] for item in json.loads((FIELD / "results.json").read_text())["results"]
                    if item["targetid"] == TARGET)
    if sha256(spectrum.read_bytes()).hexdigest() != expected:
        raise ValueError("Changed archived spectrum")
    table = ascii.read(spectrum, format="ipac")
    result = []
    for detector in range(1, 7):
        band = [(float(r["lambda"]), str(r["obs_publisher_did"])) for r in
                table["lambda", "det_id", "data_collection", "deep_flg", "obs_publisher_did"]
                if r["det_id"] == detector and r["data_collection"] == "dr1" and r["deep_flg"] == "false"]
        center = median(wave for wave, _ in band)
        wave, did = min(band, key=lambda row: (abs(row[0]-center), row[1]))
        item = archive[did]
        base = urlsplit(item["access_url"])
        if (base.scheme, base.netloc) != ("https", HOST) or not base.path.startswith(
                "/ibe/data/spherex/dr1/") or not base.path.endswith(".fits") or base.query or base.fragment:
            raise ValueError("Unexpected IRSA cutout service")
        if item["obs_collection"] != "spherex_dr1" or item["energy_bandpassname"] != f"SPHEREx-D{detector}":
            raise ValueError("Incorrect archive release or detector")
        coords = [source["ra"], source["dec"]]
        query = urlencode({"center": ",".join(map(str, coords)), "size": 0.02})
        result.append({"detector": detector, "targetid": TARGET, "position_deg": coords,
                       "wavelength_um": wave, "median_um": center, "publisher_did": did,
                       "filename": f"fresh-field-detector-{detector}.fits", "url": base.geturl()+"?"+query})
    return result


def obtain(item, directory):
    path = directory / item["filename"]
    if path.exists():
        raise ValueError(f"Cutout already exists: {path}")
    with urlopen(item["url"], timeout=45) as response:
        if response.status != 200 or urlsplit(response.url).netloc != HOST:
            raise ValueError("Unexpected IRSA response")
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not data.startswith(b"SIMPLE  ="):
        raise ValueError("Invalid or oversized cutout")
    path.write_bytes(data)
    return {**item, "fits_sha256": sha256(data).hexdigest(), "bytes": len(data)}


def summarize(raw):
    result = {}
    for model, trials in raw["fits"].items():
        result[model] = []
        for radius in RADII:
            rows = [abs(t["fraction"]) for t in trials if t["radius"] == radius]
            result[model].append({"radius": radius, "passes": sum(v < MAX_FRACTION for v in rows),
                                  "directions": len(rows), "max_abs_fraction": max(rows)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "fetch", "score"))
    parser.add_argument("path", type=Path, help="Footprint HTML for freeze, local cutout directory otherwise")
    args = parser.parse_args()
    if args.phase == "freeze":
        output = plan(args.path)
    elif args.phase == "fetch":
        selection = json.loads((ROOT / "detector-plan.json").read_text())
        with ThreadPoolExecutor(max_workers=3) as pool:
            output = list(pool.map(lambda row: obtain(row, args.path), selection))
    else:
        receipt = json.loads((ROOT / "detector-downloads.json").read_text())
        selection = json.loads((ROOT / "detector-plan.json").read_text())
        if [{key: row[key] for key in pin} for row, pin in zip(receipt, selection, strict=True)] != selection:
            raise ValueError("Download receipt differs from frozen detector plan")
        if sorted(row["detector"] for row in receipt) != list(range(1, 7)):
            raise ValueError("Expected exactly one pinned cutout per detector")
        output = []
        for row in receipt:
            scored = measure(args.path / row["filename"], row)
            output.append({**row, "usable_pixels": scored["usable_pixels"],
                           "summary": summarize(scored), "response": scored["fits"]})
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
