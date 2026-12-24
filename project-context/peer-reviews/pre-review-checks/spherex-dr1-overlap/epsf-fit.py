"""Single-exposure least-squares diagnostic for the pinned public DR1 cutout."""
from hashlib import sha256
import json
from pathlib import Path

from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
import numpy as np
from scipy.interpolate import RectBivariateSpline

ROOT = Path(__file__).resolve().parent
ORIGINAL = json.loads((ROOT / "first-cutout-receipt.json").read_text())
PATH = ROOT / "first-cutout.fits"
assert sha256(PATH.read_bytes()).hexdigest() == ORIGINAL["fits_sha256"]
SOURCE = 1 << 21
RNG = np.random.default_rng(2718)

with fits.open(PATH, checksum=True) as hdus:
    image = hdus["IMAGE"].data.astype(float)
    variance = hdus["VARIANCE"].data.astype(float)
    flags = hdus["FLAGS"].data.astype(np.int64)
    metadata = hdus["IMAGE"].header
    coords = SkyCoord(*ORIGINAL["center_deg"], unit=u.deg, frame="icrs")
    x0, y0 = WCS(metadata, fobj=hdus).celestial.world_to_pixel(coords)
    x0, y0 = float(x0), float(y0)
    parent_x, parent_y = 1 + x0 - metadata["CRPIX1A"], 1 + y0 - metadata["CRPIX2A"]
    library = hdus["EPSF"]
    calibration = library.data
    index = int(np.argmin((calibration["XCENTER"] - parent_x)**2 +
                         (calibration["YCENTER"] - parent_y)**2))
    zone = calibration[index]
    epsf = zone["EPSF"].astype(float)
    y_grid = (np.arange(epsf.shape[0]) - (epsf.shape[0] - 1) / 2) / library.header["OVSMPY"]
    x_grid = (np.arange(epsf.shape[1]) - (epsf.shape[1] - 1) / 2) / library.header["OVSMPX"]

spline = RectBivariateSpline(y_grid, x_grid, epsf)
y, x = np.indices(image.shape, dtype=float)
usable = (np.isfinite(image) & np.isfinite(variance) & (variance > 0) &
          ((flags & ~SOURCE) == 0))

def template(dx=0, dy=0):
    shifted_x, shifted_y = x - (x0 + dx), y - (y0 + dy)
    support = ((shifted_x >= x_grid[0]) & (shifted_x <= x_grid[-1]) &
               (shifted_y >= y_grid[0]) & (shifted_y <= y_grid[-1]))
    stamp = np.where(support, spline.ev(shifted_y, shifted_x), 0.0)
    integral = stamp.sum()
    assert np.isfinite(integral) and integral > 0
    return stamp / integral

def design(stamp, mask, plane):
    columns = [stamp, np.ones_like(stamp)]
    if plane:
        columns += [(x - x0) / image.shape[1], (y - y0) / image.shape[0]]
    inverse_sd = 1 / np.sqrt(variance[mask])
    matrix = np.stack([value[mask] for value in columns], axis=1) * inverse_sd[:, None]
    if np.linalg.matrix_rank(matrix) < len(columns) or np.linalg.cond(matrix) >= 10_000:
        raise ValueError("Unidentifiable fit for this mask and background")
    return matrix, inverse_sd

def fit(data, stamp, mask, plane):
    matrix, scale = design(stamp, mask, plane)
    whitened_data = data[mask] * scale
    coefficients = np.linalg.lstsq(matrix, whitened_data, rcond=None)[0]
    residual = whitened_data - matrix @ coefficients
    sigma = float(np.sqrt(np.linalg.inv(matrix.T @ matrix)[0, 0]))
    return dict(amplitude=float(coefficients[0]), diagonal_sigma=sigma,
                chi2=float(residual @ residual), dof=len(residual) - len(coefficients),
                pixels=int(mask.sum()), condition=float(np.linalg.cond(matrix)))

stamp = template()
constant = fit(image, stamp, usable, False)
plane = fit(image, stamp, usable, True)
try:
    source_excluded = fit(image, stamp, usable & (flags == 0), True)
except ValueError:
    source_excluded = None
offsets = {f"{dx:+.2f},{dy:+.2f}": fit(image, template(dx, dy), usable, True)
           for dx, dy in ((.25, 0), (-.25, 0), (0, .25), (0, -.25))}

matrix, _ = design(stamp, usable, True)
sigma = plane["diagonal_sigma"]
injection = 3 * sigma
whitened_mean = matrix @ [injection, 0.1, 0.03, -0.02]
simulated = whitened_mean[:, None] + RNG.standard_normal((matrix.shape[0], 2000))
recovered = np.linalg.lstsq(matrix, simulated, rcond=None)[0][0]
normalized = (recovered - injection) / sigma
bias = float(normalized.mean())
coverage = float((np.abs(normalized) <= 1).mean())
increment = fit(image + injection * stamp, stamp, usable, True)["amplitude"] - plane["amplitude"]
assert abs(bias) <= 0.1 and abs(coverage - 0.683) <= 0.04
assert np.isclose(increment, injection, rtol=1e-10, atol=1e-12)

receipt = dict(targetid=ORIGINAL["targetid"], fits_sha256=ORIGINAL["fits_sha256"],
               x_y=[x0, y0], parent_x_y=[parent_x, parent_y],
               epsf_zone=[int(zone["BINX"]), int(zone["BINY"])],
               amplitude_unit="sum of native pixel surface brightness (MJy/sr)",
               constant_background=constant, planar_background=plane,
               excluding_source_flag=source_excluded, position_offsets=offsets,
               synthetic_trials=2000, injection_amplitude=injection,
               injection_normalized_bias=bias, injection_one_sigma_coverage=coverage,
               injection_into_real_cutout_increment=increment)
print(json.dumps(receipt, indent=2))
(ROOT / "epsf-fit-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")

def render_diagnostic():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matrix, weights = design(stamp, usable, True)
    coefficients = np.linalg.lstsq(matrix, image[usable] * weights, rcond=None)[0]
    background = coefficients[1] + coefficients[2] * (x - x0) / image.shape[1] + coefficients[3] * (y - y0) / image.shape[0]
    noise = np.full_like(image, np.nan)
    noise[usable] = np.sqrt(variance[usable])
    observed = (image - background) / noise
    modeled = coefficients[0] * stamp / noise
    residual = observed - modeled

    with plt.rc_context({"font.family": "DejaVu Sans", "text.color": "#142530",
                         "axes.labelcolor": "#142530", "axes.titlepad": 9}):
        figure, panels = plt.subplots(1, 3, figsize=(10.2, 4.1), layout="constrained")
        figure.suptitle("One SPHEREx exposure at a DESI galaxy position", fontsize=17, fontweight="bold")
        for panel, values, title in zip(
            panels, [observed, modeled, residual],
            ["Observed minus background", "Fitted point template", "Fit residual"], strict=True
        ):
            color = panel.imshow(values, origin="lower", cmap="RdBu_r", vmin=-4, vmax=4, interpolation="nearest")
            panel.scatter([x0], [y0], marker="+", s=65, color="#1a252b", linewidths=1)
            panel.set(title=title, xlabel="Cutout x (pixel)", xticks=[0, 5, 11], yticks=[0, 5, 11])
        panels[0].set_ylabel("Cutout y (pixel)")
        figure.colorbar(color, ax=panels, shrink=0.85, label="Brightness / diagonal pixel noise")
        figure.savefig(ROOT / "epsf-diagnostic.png", dpi=170, facecolor="white")

if __name__ == "__main__":
    import sys
    if "--figure" in sys.argv:
        render_diagnostic()
