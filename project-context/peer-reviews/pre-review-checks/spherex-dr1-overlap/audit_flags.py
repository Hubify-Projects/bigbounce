"""Audit the flags in hash-pinned SPHEREx DR1 cutouts without refitting."""
from hashlib import sha256
import json
from pathlib import Path

from astropy.io import fits
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = 1 << 21
APERTURE_RADIUS_PIXELS = 2.5


def summarize(flags, good_values, region):
    values = flags[region]
    finite = good_values[region]
    bit_counts = {
        str(bit): int(np.count_nonzero(values & (1 << bit)))
        for bit in range(32)
        if np.any(values & (1 << bit))
    }
    return {
        "pixels": int(values.size),
        "source_only": int(np.count_nonzero(values == SOURCE)),
        "non_source_flag": int(np.count_nonzero(values & ~SOURCE)),
        "flag_bits": bit_counts,
        "invalid_image_or_variance": int(np.count_nonzero(~finite)),
        "fit_eligible": int(np.count_nonzero(finite & ((values & ~SOURCE) == 0))),
    }


def audit(path, record, expected_fit_pixels):
    digest = sha256(path.read_bytes()).hexdigest()
    assert digest == record["fits_sha256"], path
    with fits.open(path, checksum=True) as hdus:
        flags = hdus["FLAGS"].data.astype(np.int64)
        signal = hdus["IMAGE"].data
        variance = hdus["VARIANCE"].data
        good = np.isfinite(signal) & np.isfinite(variance) & (variance > 0)
    x0, y0 = record["target_x_y"]
    y, x = np.indices(flags.shape)
    aperture = (x - x0)**2 + (y - y0)**2 <= APERTURE_RADIUS_PIXELS**2
    full = summarize(flags, good, np.ones(flags.shape, dtype=bool))
    assert full["fit_eligible"] == expected_fit_pixels, (path, full, expected_fit_pixels)
    return {
        "file": path.name,
        "fits_sha256": digest,
        "target_x_y": [x0, y0],
        "target_pixel_flag": int(flags[round(y0), round(x0)]),
        "cutout": full,
        "aperture": summarize(flags, good, aperture),
    }


if __name__ == "__main__":
    first = json.loads((ROOT / "first-cutout-receipt.json").read_text())
    first["target_x_y"] = first["target_xy_zero_indexed"]
    fit = json.loads((ROOT / "epsf-fit-receipt.json").read_text())
    repeat = json.loads((ROOT / "repeat" / "paired-fit-receipt.json").read_text())
    result = [audit(ROOT / "first-cutout.fits", first, fit["planar_background"]["pixels"])]
    for item in repeat["result"]:
        result.append(audit(ROOT / "repeat" / item["filename"], item, item["usable_pixels"]))
    print(json.dumps({"aperture_radius_pixels": APERTURE_RADIUS_PIXELS, "cutouts": result}, indent=2))
