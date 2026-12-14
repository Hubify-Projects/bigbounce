"""Acquire a frozen set of small IRSA cutouts for the repeat-exposure pilot."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
MAX_BYTES = 4_300_000

class Rows(HTMLParser):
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

def candidates(target):
    target_id = target["targetid"]
    pins = ROOT / "candidate-pins.json"
    if pins.exists():
        return json.loads(pins.read_text())[target_id]
    html = (PARENT / f"irsa-{target_id}.html").read_bytes()
    assert sha256(html).hexdigest() == target["response_sha256"]
    parser = Rows()
    parser.feed(html.decode("utf-8"))
    fields, *records = parser.rows
    records = [dict(zip(fields, record, strict=True)) for record in records]
    d1 = sorted((r for r in records if r["energy_bandpassname"] == "SPHEREx-D1"),
                key=lambda r: (r["obs_id"], r["obs_publisher_did"]))
    unique = {item["obs_publisher_did"] for item in d1}
    assert len(d1) == len(unique) and len(d1) >= 5
    result = []
    for index, row in enumerate(d1):
        url = row["access_url"]
        parsed = urlparse(url)
        assert parsed.scheme == "https" and parsed.netloc == "irsa.ipac.caltech.edu"
        assert parsed.path.startswith("/ibe/data/spherex/dr1/") and parsed.path.endswith(".fits")
        assert not parsed.query and not parsed.fragment
        position = [target["ra"], target["dec"]]
        query = urlencode({"center": ",".join(map(str, position)), "size": 0.02})
        result.append(dict(targetid=target_id, position_deg=position,
                           obs_id=row["obs_id"], publisher_did=row["obs_publisher_did"],
                           archive_selection_sha256=target["response_sha256"],
                           filename=f"{target_id}-{index}.fits", url=f"{url}?{query}"))
    return result

def download(item):
    path = ROOT / item["filename"]
    with urlopen(item["url"], timeout=45) as response:
        assert response.status == 200
        assert urlparse(response.url).netloc == "irsa.ipac.caltech.edu"
        payload = response.read(MAX_BYTES + 1)
        assert len(payload) <= MAX_BYTES and payload.startswith(b"SIMPLE  =")
    path.write_bytes(payload)
    return dict(item, fits_sha256=sha256(payload).hexdigest(), bytes=len(payload))

if __name__ == "__main__":
    match = json.loads((PARENT / "overlap-receipt.json").read_text())["matches"]
    selection = []
    for target in match:
        collection = candidates(target)
        for index in range(5):
            exposure = collection[((len(collection)-1)*index)//4]
            selection.append(dict(exposure, filename=f"{target['targetid']}-{index}.fits"))
    assert len(selection) == 15
    (ROOT / "selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    with ThreadPoolExecutor(max_workers=3) as pool:
        downloaded = list(pool.map(download, selection))
    assert len(downloaded) == 15
    payload_bytes = sum(item["bytes"] for item in downloaded)
    assert payload_bytes <= 15 * MAX_BYTES
    manifest = dict(downloaded=downloaded, payload_bytes=payload_bytes)
    (ROOT / "download-receipt.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{len(downloaded)} cutouts, {payload_bytes:,} payload bytes")
