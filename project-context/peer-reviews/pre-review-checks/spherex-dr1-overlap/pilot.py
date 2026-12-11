"""Join three public DESI sky positions to SPHEREx DR1 archive footprint metadata."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen

from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
import numpy as np

ROOT = Path(__file__).resolve().parent
DESI = ROOT / "desi-redrock-23040.fits"
SIA = "https://irsa.ipac.caltech.edu/SIA"
MAX_RESPONSE = 2_000_000

class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in {"td", "th"}:
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        if tag == "tr" and self.row:
            self.rows.append(self.row)

def lookup(target):
    query = urlencode({
        "COLLECTION": "spherex_dr1",
        "POS": f"circle {target['ra']:.8f} {target['dec']:.8f} 0.0001",
        "RESPONSEFORMAT": "HTML",
    })
    url = f"{SIA}?{query}"
    with urlopen(url, timeout=30) as response:
        payload = response.read(MAX_RESPONSE + 1)
    assert len(payload) <= MAX_RESPONSE
    parser = TableParser()
    parser.feed(payload.decode("utf-8"))
    columns = parser.rows[0]
    assert {"obs_publisher_did", "access_url", "energy_bandpassname", "obs_collection"} <= set(columns)
    rows = [dict(zip(columns, row, strict=True)) for row in parser.rows[1:]]
    assert rows and all(row["obs_collection"] == "spherex_dr1" for row in rows)
    assert all(urlparse(row["access_url"]).netloc == "irsa.ipac.caltech.edu" for row in rows)
    keys = {row["obs_publisher_did"] for row in rows}
    assert len(rows) == len(keys)
    (ROOT / f"irsa-{target['targetid']}.html").write_bytes(payload)
    bands = dict(sorted((band, sum(row["energy_bandpassname"] == band for row in rows))
                        for band in {row["energy_bandpassname"] for row in rows}))
    selected_cutout = min(rows, key=lambda item: (item["energy_bandpassname"], item["obs_publisher_did"]))
    return dict(target, query=url, payload_bytes=len(payload), response_sha256=sha256(payload).hexdigest(),
                obs_image_count=len(rows), band_counts=bands, first_exposure=selected_cutout["access_url"])

with fits.open(DESI, checksum=True) as hdus:
    redshift = hdus["REDSHIFTS"].data
    fibermap = hdus["FIBERMAP"].data
    assert np.array_equal(redshift["TARGETID"], fibermap["TARGETID"])
    distance = SkyCoord(56*u.deg, -9*u.deg).separation(
        SkyCoord(fibermap["TARGET_RA"]*u.deg, fibermap["TARGET_DEC"]*u.deg)).deg
    eligible = (redshift["SPECTYPE"] == "GALAXY") & (redshift["ZWARN"] == 0) & (distance <= .10)
    selected = sorted(np.flatnonzero(eligible), key=lambda i: (distance[i], int(redshift["TARGETID"][i])))[:3]
    assert len(selected) == 3
    targets = [
        dict(targetid=str(redshift["TARGETID"][i]), ra=float(fibermap["TARGET_RA"][i]),
             dec=float(fibermap["TARGET_DEC"][i]), z=float(redshift["Z"][i]),
             zerr=float(redshift["ZERR"][i]), distance_deg=float(distance[i]))
        for i in selected
    ]

with ThreadPoolExecutor(max_workers=3) as pool:
    matches = list(pool.map(lookup, targets))
result = dict(desi_sha256=sha256(DESI.read_bytes()).hexdigest(), desi_bytes=DESI.stat().st_size,
              cone_eligible=int(eligible.sum()), matches=matches)
print(json.dumps(result, indent=2))
(ROOT / "overlap-receipt.json").write_text(json.dumps(result, indent=2) + "\n")
