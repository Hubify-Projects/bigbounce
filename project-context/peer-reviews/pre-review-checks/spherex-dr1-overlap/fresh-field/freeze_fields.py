"""Freeze three DESI tile rosters before retrieval of any target redshifts."""
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io.votable import parse_single_table

ROOT = Path(__file__).resolve().parent
TAP = "https://datalab.noirlab.edu/tap/sync"
SIA = "https://irsa.ipac.caltech.edu/SIA"
ANCHORS = [(35, 5, "development"), (150, 2, "development"), (210, 10, "sealed")]
DEVELOPMENT_TARGETS = {"39627568986458540", "39627568986458862", "39627568986459672"}
BANDS = {f"SPHEREx-D{i}" for i in range(1, 7)}
SIZE = 24


def checksum(payload):
    return sha256(payload).hexdigest()


def get(url, cached_path):
    if cached_path.exists():
        return cached_path.read_bytes()
    with urlopen(url, timeout=30) as response:
        payload = response.read(2_500_001)
    if len(payload) > 2_500_000:
        raise ValueError(f"catalog response exceeds the explicit byte budget for {cached_path.name}")
    cached_path.write_bytes(payload)
    return payload


def tap(query, stem, header):
    (ROOT / f"{stem}.adql").write_text(query + "\n")
    url = TAP + "?" + urlencode(dict(REQUEST="doQuery", LANG="ADQL", FORMAT="csv", QUERY=query))
    payload = get(url, ROOT / f"{stem}.response")
    if payload.lstrip().startswith(b"<?xml"):
        table = parse_single_table(io.BytesIO(payload)).to_table()
        if set(table.colnames) != header:
            raise ValueError(f"Unexpected columns or TAP error for {stem}: {table.colnames}")
        rows = [{column: str(row[column]) for column in table.colnames} for row in table]
    else:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
        if set(reader.fieldnames or []) != header:
            raise ValueError(f"Unexpected columns for {stem}: {reader.fieldnames}")
        rows = list(reader)
    return rows, checksum(payload), len(payload)


def tile_candidates(anchor):
    ra, dec, role = anchor
    query = f"""SELECT tileid,tilera,tiledec,nexp FROM desi_dr1.tile
WHERE survey='main' AND program='bright' AND nexp>0
AND tilera BETWEEN {ra-9} AND {ra+9} AND tiledec BETWEEN {dec-8} AND {dec+8}
ORDER BY tileid"""
    rows, digest, size = tap(query, f"tile-anchor-{ra}-{dec}", {"tileid","tilera","tiledec","nexp"})
    center = SkyCoord(ra*u.deg, dec*u.deg)
    rows = [row for row in rows if center.separation(
        SkyCoord(float(row["tilera"])*u.deg, float(row["tiledec"])*u.deg)).deg <= 8]
    if not rows:
        raise ValueError(f"No observed bright tile near {ra}, {dec}")
    chosen = min(rows, key=lambda row: (
        center.separation(SkyCoord(float(row["tilera"])*u.deg, float(row["tiledec"])*u.deg)).deg,
        int(row["tileid"]),
    ))
    return {
        "tile": int(chosen["tileid"]), "ra": float(chosen["tilera"]), "dec": float(chosen["tiledec"]),
        "role": role, "anchor": [ra, dec], "responses": [{"sha256": digest, "bytes": size}],
    }


def targets(field):
    tile, ra, dec = (field[key] for key in ("tile", "ra", "dec"))
    query = f"""SELECT TOP 5001 z.targetid,p.ra,p.dec,p.flux_r,p.flux_ivar_g,p.flux_ivar_r,p.flux_ivar_z
FROM desi_dr1.ztile z JOIN desi_dr1.photometry p ON z.targetid=p.targetid
WHERE z.tileid={tile} AND z.survey='main' AND z.program='bright'
AND 't'=z.zcat_primary AND z.zwarn=0 AND z.spectype='GALAXY'
AND p.flux_r>=13.1825674 AND p.flux_ivar_g>0 AND p.flux_ivar_r>0 AND p.flux_ivar_z>0
AND p.ra BETWEEN {ra-0.50} AND {ra+0.50} AND p.dec BETWEEN {dec-0.45} AND {dec+0.45}
ORDER BY z.targetid"""
    columns = {"targetid","ra","dec","flux_r","flux_ivar_g","flux_ivar_r","flux_ivar_z"}
    rows, digest, size = tap(query, f"tile-{tile}-targets", columns)
    if len(rows) >= 5001 or len(rows) != len({row["targetid"] for row in rows}):
        raise ValueError(f"Truncated or duplicated target inventory for {tile}")
    field["responses"].append({"sha256": digest, "bytes": size})
    center = SkyCoord(ra*u.deg, dec*u.deg)
    rows = [row for row in rows if center.separation(
        SkyCoord(float(row["ra"])*u.deg, float(row["dec"])*u.deg)).deg <= 0.45]
    field["catalog_eligible"] = len(rows)
    ordered = sorted(rows, key=lambda row: checksum(f"spherex-dr1-fresh-field-v1:{row['targetid']}".encode()))
    return [row for row in ordered if row["targetid"] not in DEVELOPMENT_TARGETS]


class Footprints(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th"):
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        if tag == "tr" and self.row:
            self.rows.append(self.row)


def footprints(row):
    ra, dec = float(row["ra"]), float(row["dec"])
    url = SIA + "?" + urlencode(dict(COLLECTION="spherex_dr1",
        POS=f"circle {ra:.8f} {dec:.8f} 0.0001", RESPONSEFORMAT="HTML", MAXREC=1000))
    payload = get(url, ROOT / "footprints" / f"{row['targetid']}.html")
    parser = Footprints()
    parser.feed(payload.decode("utf-8"))
    header, *rows = parser.rows
    assert {"obs_publisher_did","energy_bandpassname","obs_collection"} <= set(header)
    assert len(rows) < 1000
    entries = [dict(zip(header, values, strict=True)) for values in rows]
    assert all(entry["obs_collection"] == "spherex_dr1" for entry in entries)
    assert len(entries) == len({entry["obs_publisher_did"] for entry in entries})
    counts = {band: sum(entry["energy_bandpassname"] == band for entry in entries) for band in sorted(BANDS)}
    return {**row, "footprint_counts": counts, "coverage_passed": all(counts.values()),
        "sia_bytes": len(payload), "sia_sha256": checksum(payload)}


def main():
    (ROOT / "footprints").mkdir(exist_ok=True)
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=3) as workers:
        fields = list(workers.map(tile_candidates, ANCHORS))
        rows = list(workers.map(targets, fields))
        all_ids = [row["targetid"] for field_rows in rows for row in field_rows]
        if len(all_ids) != len(set(all_ids)):
            raise ValueError("Candidate target overlap across supposedly disjoint fields")
        for field, candidates in zip(fields, rows, strict=True):
            examined = []
            approved = []
            for offset in range(0, len(candidates), 4):
                batch = candidates[offset:offset+4]
                for item in workers.map(footprints, batch):
                    examined.append(item)
                    if item["coverage_passed"] and len(approved) < SIZE:
                        approved.append(item)
                if len(approved) == SIZE:
                    break
            field["examined"] = examined
            field["roster"] = approved
            print(field["role"], field["tile"], len(candidates), len(examined), len(approved), flush=True)
    result = {"protocol_sha256": checksum((ROOT / "protocol.md").read_bytes()), "fields": fields,
        "sia_bytes": sum(r["sia_bytes"] for f in fields for r in f["examined"]),
        "tap_bytes": sum(r["bytes"] for f in fields for r in f["responses"]),
        "wall_seconds": round(time.monotonic() - start, 3)}
    (ROOT / "frozen-fields.json").write_text(json.dumps(result, indent=2) + "\n")
    for field in fields:
        roster = field["roster"]
        selected = roster if field["role"] == "sealed" else roster[:2]
        with (ROOT / f"tile-{field['tile']}-{field['role']}.csv").open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["targetid", "ra", "dec"])
            writer.writerows((r["targetid"],r["ra"],r["dec"]) for r in selected)


if __name__ == "__main__":
    main()
