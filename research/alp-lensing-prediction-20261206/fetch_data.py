"""Fetch the pinned LAMBDA archive in verified contiguous byte ranges."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import shutil
from urllib.request import Request, urlopen

URL = "https://lambda.gsfc.nasa.gov/data/suborbital/ACT/ACT_dr6/likelihood/data/ACT_dr6_likelihood_v1.2.tgz"
TOTAL = 361306879
ETAG = '"15891aff-610583162f800"'
ARCHIVE = Path("ACT_dr6_likelihood_v1.2.tgz")
PARTS = Path("releases")
PARTS.mkdir(exist_ok=True)


def attempt(span):
    lo, stop = span
    target = PARTS / f"{lo}-{stop}.part"
    end = stop - 1
    for retry in range(3):
        written = target.stat().st_size if target.exists() else 0
        if written == stop - lo:
            return target
        if written > stop - lo:
            raise ValueError("Partial download is larger than its declared range")
        start = lo + written
        req = Request(URL, headers={"Range": f"bytes={start}-{end}", "If-Match": ETAG})
        try:
            with urlopen(req, timeout=30) as response, target.open("ab") as file:
                if response.status != 206 or response.headers.get("ETag") != ETAG:
                    raise ValueError("Unexpected release identity or range status")
                if response.headers.get("Content-Range") != f"bytes {start}-{end}/{TOTAL}":
                    raise ValueError("Unexpected source byte range")
                shutil.copyfileobj(response, file, 1024*1024)
        except OSError:
            if retry == 2:
                raise
    if target.stat().st_size != stop-lo:
        raise ValueError("Incomplete source data")
    return target


def main():
    starts = list(range(0, TOTAL, 48 * 1024**2))
    ranges = list(zip(starts, starts[1:]+[TOTAL], strict=True))
    with ThreadPoolExecutor(max_workers=8) as pool:
        pieces = list(pool.map(attempt, ranges))
    staged = PARTS / ARCHIVE.name
    digest = sha256()
    with staged.open("wb") as out:
        for piece in pieces:
            with piece.open("rb") as inp:
                while block := inp.read(1024**2):
                    out.write(block)
                    digest.update(block)
    if staged.stat().st_size != TOTAL:
        raise ValueError("Unexpected assembled release size")
    published = PARTS / "pinned-lensing.tgz"
    os.replace(staged, published)
    print(f"{digest.hexdigest()}  {published}", flush=True)


if __name__ == "__main__":
    main()
