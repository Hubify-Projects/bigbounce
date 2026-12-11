"""Measure fixed-position brightness sums and approximate local spectral overlap."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from astropy import log, units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
import numpy as np
from scipy.interpolate import RectBivariateSpline

ROOT = Path(__file__).resolve().parent
SOURCE = 1 << 21

def measure(file, item):
    assert sha256(file.read_bytes()).hexdigest() == item["fits_sha256"]
    with fits.open(file, checksum=True) as hdus:
        image_hdu = hdus["IMAGE"]
        header = image_hdu.header
        signal = image_hdu.data.astype(float)
        variance = hdus["VARIANCE"].data.astype(float)
        flags = hdus["FLAGS"].data.astype(np.int64)
        sky = SkyCoord(*item["position_deg"], unit=u.deg, frame="icrs")
        x0, y0 = map(float, WCS(header, fobj=hdus).celestial.world_to_pixel(sky))
        assert 0 <= x0 < signal.shape[1] and 0 <= y0 < signal.shape[0]
        with log.log_to_list(filter_level="INFO"):
            spectral = WCS(header, fobj=hdus, key="W")
        spectral.sip = None
        wavelength, bandwidth = (float(value.to_value(u.um)) for value in spectral.pixel_to_world(x0, y0))
        assert np.isfinite(wavelength) and np.isfinite(bandwidth) and bandwidth > 0
        library = hdus["EPSF"]
        parent_x, parent_y = 1 + x0 - header["CRPIX1A"], 1 + y0 - header["CRPIX2A"]
        radius = (library.data["XCENTER"] - parent_x)**2 + (library.data["YCENTER"] - parent_y)**2
        zone = library.data[int(np.argmin(radius))]
        kernel = zone["EPSF"].astype(float)
        oversampling = library.header["OVSMPY"], library.header["OVSMPX"]
        y_grid, x_grid = [(np.arange(size) - (size - 1) / 2) / step
                          for size, step in zip(kernel.shape, oversampling, strict=True)]
        metadata = dict(midpoint_mjd=float(header["MJD-AVG"]), target_x_y=[x0, y0],
                        parent_x_y=[parent_x, parent_y], wavelength_um=wavelength,
                        bandwidth_um=bandwidth, zone=[int(zone["BINX"]), int(zone["BINY"])])

    y, x = np.indices(signal.shape, dtype=float)
    dy, dx = y - y0, x - x0
    inside = (dy >= y_grid[0]) & (dy <= y_grid[-1]) & (dx >= x_grid[0]) & (dx <= x_grid[-1])
    stamp = np.where(inside, RectBivariateSpline(y_grid, x_grid, kernel).ev(dy, dx), 0.0)
    assert np.isfinite(stamp.sum()) and stamp.sum() > 0
    stamp /= stamp.sum()
    valid = np.isfinite(signal) & np.isfinite(variance) & (variance > 0) & ((flags & ~SOURCE) == 0)
    weight = np.reciprocal(np.sqrt(variance[valid]))
    background = np.stack([np.ones(signal.shape)[valid], dx[valid]/signal.shape[1],
                           dy[valid]/signal.shape[0]], axis=1) * weight[:, None]
    template = stamp[valid] * weight
    matrix = np.column_stack((template, background))
    condition = float(np.linalg.cond(matrix))
    metadata.update(usable_pixels=int(valid.sum()), source_pixels=int(((flags & SOURCE) != 0).sum()),
                    condition=condition)
    if np.linalg.matrix_rank(matrix) != 4 or condition >= 10000:
        return dict(item, **metadata, fit_status="unidentifiable")
    basis, _ = np.linalg.qr(background, mode="reduced")
    contrast = template - basis @ (basis.T @ template)
    observed = signal[valid] * weight
    cleaned = observed - basis @ (basis.T @ observed)
    amplitude = float(contrast @ cleaned / (contrast @ contrast))
    diagonal_sigma = float(1 / np.linalg.norm(contrast))
    residual = cleaned - amplitude * contrast
    return dict(item, **metadata, fit_status="fit", amplitude=amplitude,
                diagonal_sigma=diagonal_sigma, chi2=float(residual @ residual), dof=len(residual)-4)

def overlap(left, right):
    endpoints = [(r["wavelength_um"]-r["bandwidth_um"]/2, r["wavelength_um"]+r["bandwidth_um"]/2)
                 for r in (left, right)]
    (lo1, hi1), (lo2, hi2) = endpoints
    return max(0.0, min(hi1, hi2)-max(lo1, lo2)) / (max(hi1, hi2)-min(lo1, lo2))

def repeat_pairs(measurements):
    candidates = []
    for left, right in combinations(measurements, 2):
        if left["targetid"] != right["targetid"] or left["publisher_did"] == right["publisher_did"]:
            continue
        separation = abs(left["midpoint_mjd"] - right["midpoint_mjd"])
        intersection = overlap(left, right)
        if separation >= 0.02 and intersection >= 0.70:
            candidates.append((intersection, separation, left, right))
    chosen = []
    used = set()
    for intersection, separation, left, right in sorted(candidates,
            key=lambda item: (-item[0], item[2]["filename"], item[3]["filename"])):
        files = {left["filename"], right["filename"]}
        if files & used:
            continue
        used |= files
        both_fit = left["fit_status"] == right["fit_status"] == "fit"
        difference = left["amplitude"] - right["amplitude"] if both_fit else None
        uncertainty = np.hypot(left["diagonal_sigma"], right["diagonal_sigma"]) if both_fit else None
        chosen.append(dict(targetid=left["targetid"], exposures=sorted(files),
                           wavelength_union_overlap=intersection, separation_days=separation,
                           signed_difference=difference, diagonal_sigma=uncertainty,
                           standardized_difference=difference/uncertainty if both_fit else None))
    return chosen, len(candidates)

if __name__ == "__main__":
    manifest = json.loads((ROOT / "download-receipt.json").read_text())
    measurements = [measure(ROOT / item["filename"], item) for item in manifest["downloaded"]]
    pairs, total_candidates = repeat_pairs(measurements)
    receipt = dict(payload_bytes=manifest["payload_bytes"], measurements=measurements,
                   qualified_candidate_pairs=total_candidates, disjoint_repeat_pairs=pairs)
    (ROOT / "measurement-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    for item in measurements:
        print(item["filename"], item["fit_status"], f"{item['wavelength_um']:.5f} um",
              item.get("amplitude"), item.get("diagonal_sigma"))
    print(f"{total_candidates} eligible candidates, {len(pairs)} disjoint repeats")
    print(json.dumps(pairs, indent=2))
