"""Quantify single-source fit leakage on 13 pinned DR1 cutouts."""
import argparse
from hashlib import sha256
import json
from math import ceil, cos, floor, radians, sin
from pathlib import Path

from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
import numpy as np
from scipy.interpolate import RectBivariateSpline

ROOT = Path(__file__).resolve().parent
RADII = (0, 0.5, 1, 1.5, 2, 2.5, 3)
MAX_FRACTION = 0.025
SOURCE = 1 << 21


def sample(spline, grids, dx, dy):
    iy, ix = grids
    within = (dx >= ix[0]) & (dx <= ix[-1]) & (dy >= iy[0]) & (dy <= iy[-1])
    return np.where(within, spline.ev(dy, dx), 0.0)


def point_template(spline, grids, x, y, x0, y0):
    iy, ix = grids
    fy, fx = np.meshgrid(
        np.arange(floor(y0 + iy[0]), ceil(y0 + iy[-1]) + 1),
        np.arange(floor(x0 + ix[0]), ceil(x0 + ix[-1]) + 1),
        indexing="ij",
    )
    total = sample(spline, grids, fx - x0, fy - y0).sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Invalid full ePSF stamp normalization")
    return sample(spline, grids, x - x0, y - y0) / total


def cutout_inputs(path, spec):
    if sha256(path.read_bytes()).hexdigest() != spec["fits_sha256"]:
        raise ValueError(f"Changed FITS cutout: {path.name}")
    with fits.open(path, checksum=True) as hdus:
        hdu = hdus["IMAGE"]
        image = hdu.data.astype(float)
        variance = hdus["VARIANCE"].data.astype(float)
        flags = hdus["FLAGS"].data.astype(np.int64)
        sky = SkyCoord(*spec["position_deg"], unit="deg", frame="icrs")
        x0, y0 = map(float, WCS(hdu.header, fobj=hdus).celestial.world_to_pixel(sky))
        if not (0 <= x0 < image.shape[1] and 0 <= y0 < image.shape[0]):
            raise ValueError(f"Pinned position is outside the cutout: {path.name}")
        if "detector" in spec and hdu.header.get("DETECTOR") != spec["detector"]:
            raise ValueError(f"Unexpected detector in FITS: {path.name}")
        lib = hdus["EPSF"]
        parent_x, parent_y = 1 + x0 - hdu.header["CRPIX1A"], 1 + y0 - hdu.header["CRPIX2A"]
        zone = lib.data[np.argmin((lib.data["XCENTER"] - parent_x)**2 +
                                  (lib.data["YCENTER"] - parent_y)**2)]
        kernel = zone["EPSF"].astype(float)
        grids = tuple((np.arange(n) - (n - 1) / 2) / lib.header[key]
                      for n, key in zip(kernel.shape, ("OVSMPY", "OVSMPX"), strict=True))
    valid = np.isfinite(image) & np.isfinite(variance) & (variance > 0) & ((flags & ~SOURCE) == 0)
    return image, variance, valid, x0, y0, RectBivariateSpline(*grids, kernel), grids


def measure(path, spec):
    image, variance, valid, x0, y0, spline, grids = cutout_inputs(path, spec)
    y, x = np.indices(image.shape, dtype=float)
    weights = 1 / np.sqrt(variance[valid])
    target = point_template(spline, grids, x, y, x0, y0)
    wz = target[valid] * weights
    observed = image[valid] * weights
    backgrounds = {"constant": np.ones((weights.size, 1)),
                   "plane": np.column_stack((np.ones(weights.size), (x[valid]-x0)/image.shape[1],
                                              (y[valid]-y0)/image.shape[0]))}
    outputs = {}
    for name, background in backgrounds.items():
        background = background * weights[:, None]
        design = np.column_stack((wz, background))
        if np.linalg.matrix_rank(design) != design.shape[1] or np.linalg.cond(design) >= 10_000:
            raise ValueError(f"Unidentifiable fit: {path.name}, {name}")
        basis, _ = np.linalg.qr(background, mode="reduced")
        contrast = wz - basis @ (basis.T @ wz)
        denominator = float(contrast @ contrast)
        sigma = 1 / np.sqrt(denominator)
        base = np.linalg.lstsq(design, observed, rcond=None)[0][0]
        values = []
        for radius in RADII:
            for angle in ((0,) if radius == 0 else range(0, 360, 45)):
                azimuth = radians(angle)
                neighbor = point_template(spline, grids, x, y, x0 + radius * cos(azimuth),
                                          y0 + radius * sin(azimuth))
                weighted = neighbor[valid] * weights
                fraction = float(contrast @ weighted / denominator)
                fitted = np.linalg.lstsq(design, observed + 10 * sigma * weighted, rcond=None)[0][0]
                direct_error = float(abs((fitted-base)/(10*sigma) - fraction))
                if direct_error > 1e-10 or (radius == 0 and abs(fraction-1) > 1e-10):
                    raise ValueError(f"Inconsistent injection response: {path.name}, {name}")
                values.append({"radius": radius, "angle_deg": angle, "fraction": fraction,
                               "cutout_fraction": float(neighbor.sum()), "direct_error": direct_error})
        outputs[name] = values
    return {"filename": spec["filename"], "targetid": spec["targetid"],
            "fits_sha256": spec["fits_sha256"], "usable_pixels": int(valid.sum()),
            "target_cutout_fraction": float(target.sum()), "fits": outputs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Directory with first-cutout.fits and repeat/")
    args = parser.parse_args()
    parent = ROOT.parent
    first = json.loads((parent / "first-cutout-receipt.json").read_text())
    first.update(filename="first-cutout.fits", position_deg=first["center_deg"])
    matched = json.loads((parent / "repeat/paired-fit-receipt.json").read_text())["result"]
    if len(matched) != 12 or len({r["fits_sha256"] for r in [first, *matched]}) != 13:
        raise ValueError("Expected thirteen distinct pinned cutouts")
    details = [measure(args.archive / first["filename"], first)]
    details += [measure(args.archive / "repeat" / r["filename"], r) for r in matched]
    envelopes = {}
    for name in ("constant", "plane"):
        envelopes[name] = []
        for radius in RADII:
            values = [p["fraction"] for d in details for p in d["fits"][name] if p["radius"] == radius]
            envelopes[name].append({"radius": radius, "samples": len(values),
                                    "max_abs_fraction": max(map(abs, values)),
                                    "passes": sum(abs(x) < MAX_FRACTION for x in values)})
    max_error = max(p["direct_error"] for d in details for fits in d["fits"].values() for p in fits)
    print(json.dumps({"tolerance_fraction": MAX_FRACTION, "envelopes": envelopes,
                      "max_direct_error": max_error, "cutouts": details}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
