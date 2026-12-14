"""Read a SPHEREx exposure's astrometric and wavelength metadata over HTTP ranges."""
import argparse
import io
import json
import re
from time import monotonic
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS

BLOCK = 2880
CHUNK = 16 * BLOCK
LIMIT = 9 * CHUNK
HOST = "irsa.ipac.caltech.edu"

class RangeFile(io.RawIOBase):
    def __init__(self, url):
        parsed = urlparse(url)
        assert parsed.scheme == "https" and parsed.netloc == HOST
        assert parsed.path.startswith("/ibe/data/spherex/dr1/") and parsed.path.endswith(".fits")
        assert not parsed.query and not parsed.fragment
        self.url = url
        self.position = 0
        self.received = 0
        self.requests = 0
        self.cache = {}
        self.total = None
        self.etag = None
        self.modified = None
        self.cache[0] = self.fetch(0, CHUNK - 1)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        start = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.total}[whence]
        self.position = start + offset
        if self.position < 0:
            raise ValueError("Negative seek")
        return self.position

    def fetch(self, first, last):
        expected_bytes = last - first + 1
        if self.received + expected_bytes > LIMIT:
            raise ValueError("Metadata read exceeded the per-exposure byte limit")
        headers = {"Range": f"bytes={first}-{last}", "Accept-Encoding": "identity"}
        if self.etag:
            headers["If-Match"] = self.etag
        with urlopen(Request(self.url, headers=headers), timeout=18) as response:
            assert response.status == 206
            assert urlparse(response.url).netloc == HOST
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers["Content-Range"])
            assert match is not None
            seen_first, seen_last, seen_total = map(int, match.groups())
            assert (seen_first, seen_last) == (first, last) and seen_total > seen_last
            etag, modified = response.headers["ETag"], response.headers["Last-Modified"]
            assert etag.startswith('"') and etag.endswith('"') and modified
            if self.etag is None:
                self.etag, self.modified, self.total = etag, modified, seen_total
            assert (self.etag, self.modified, self.total) == (etag, modified, seen_total)
            assert int(response.headers["Content-Length"]) == expected_bytes
            payload = response.read(expected_bytes + 1)
        assert len(payload) == expected_bytes
        self.requests += 1
        self.received += len(payload)
        return payload

    def readinto(self, target):
        end = min(self.total, self.position + len(target))
        start = self.position
        while self.position < end:
            first = self.position // CHUNK * CHUNK
            last = min(first + CHUNK, self.total) - 1
            if first not in self.cache:
                self.cache[first] = self.fetch(first, last)
            stop = min(end, last + 1)
            target[self.position-start:stop-start] = self.cache[first][self.position-first:stop-first]
            self.position = stop
        return self.position - start

def lookup_many(url, targets):
    started = monotonic()
    positions = []
    with RangeFile(url) as remote, fits.open(remote, memmap=False, lazy_load_hdus=True) as hdus:
        header = hdus["IMAGE"].header
        spatial = WCS(header, fobj=hdus).celestial
        spectral_header = header.copy()
        # The alternate WCS describes the filter on detector pixels, not sky distortion.
        for key in list(spectral_header):
            if re.fullmatch(r"(A|B|AP|BP)_(ORDER|\d+_\d+)", key):
                del spectral_header[key]
        spectral = WCS(spectral_header, fobj=hdus, key="W")
        assert spectral.sip is None
        for target in targets:
            ra_deg, dec_deg = target["position_deg"]
            coords = SkyCoord(ra_deg, dec_deg, unit=u.deg, frame="icrs")
            x, y = map(float, spatial.world_to_pixel(coords))
            if not (0 <= x < header["NAXIS1"] and 0 <= y < header["NAXIS2"]):
                positions.append(dict(target, status="outside"))
                continue
            wavelength, bandwidth = (float(value.to_value(u.um)) for value in spectral.pixel_to_world(x, y))
            assert 0.70 <= wavelength <= 5.2 and 0 < bandwidth <= 0.2
            positions.append(dict(target, status="inside", parent_x_y=[x, y],
                                  wavelength_um=wavelength, bandwidth_um=bandwidth))
        return dict(url=url, midpoint_mjd=float(header["MJD-AVG"]), positions=positions,
                    full_bytes=remote.total, payload_bytes=remote.received, requests=remote.requests,
                    etag=remote.etag, last_modified=remote.modified,
                    wall_seconds=monotonic()-started)


def lookup(url, ra_deg, dec_deg):
    result = lookup_many(url, [{"position_deg": [ra_deg, dec_deg]}])
    return dict(result, **result.pop("positions")[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("ra_deg", type=float)
    parser.add_argument("dec_deg", type=float)
    args = parser.parse_args()
    print(json.dumps(lookup(**vars(args)), indent=2))
