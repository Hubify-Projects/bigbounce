"""Plot the first and defect-bearing source apertures from the audit receipt."""
from hashlib import sha256
import json
from pathlib import Path

from astropy.io import fits
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = 1 << 21
TRANSIENT = 1


def draw_cutout(ax, row, directory, radius):
    path = directory / row["file"]
    assert sha256(path.read_bytes()).hexdigest() == row["fits_sha256"], path
    flags = fits.getdata(path, "FLAGS").astype(np.int64)
    x0, y0 = row["target_x_y"]
    y, x = np.indices(flags.shape)

    colors = np.zeros(flags.shape, dtype=np.uint8)
    colors[flags == SOURCE] = 1
    colors[(flags & ~SOURCE) != 0] = 2
    ax.imshow(colors, origin="lower", interpolation="nearest", vmin=0, vmax=2,
              cmap=ListedColormap(["#f2f4fa", "#adc1ed", "#b94709"]))
    in_aperture = (x - x0)**2 + (y - y0)**2 <= radius**2
    transient = ((flags & TRANSIENT) != 0) & in_aperture
    ax.scatter(x[transient], y[transient], marker="+", color="white",
               linewidth=1.6, s=70, zorder=4)
    ax.add_patch(Circle((x0, y0), radius, fill=False, color="#182242", linewidth=1.7))
    ax.scatter([x0], [y0], marker="x", color="#182242", s=32, zorder=5)
    ax.set_xticks(range(0, flags.shape[1], 2))
    ax.set_yticks(range(0, flags.shape[0], 2))
    ax.tick_params(length=0, labelsize=10, colors="#36425f")
    for spine in ax.spines.values():
        spine.set_visible(False)

    count = row["aperture"]["non_source_flag"]
    if path.name == "first-cutout.fits":
        label = "First cutout"
    else:
        label = path.stem.replace("matched-", "").replace("396275689", "…")
    ax.set_title(f"{label}\n{count} excluded in aperture", loc="left",
                 fontsize=12, fontweight="bold", color="#182242", pad=8)


if __name__ == "__main__":
    receipt = json.loads((ROOT / "flag-audit-receipt.json").read_text())
    first, *repeat = receipt["cutouts"]
    displayed = [first, *(row for row in repeat if row["aperture"]["non_source_flag"])]
    assert len(displayed) == 4
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 8.2), facecolor="#fcfcfe")
    for ax, row in zip(axes.flat, displayed, strict=True):
        directory = ROOT if row is first else ROOT / "repeat"
        draw_cutout(ax, row, directory, receipt["aperture_radius_pixels"])
    fig.subplots_adjust(left=.085, right=.97, top=.79, bottom=.19, wspace=.17, hspace=.38)
    fig.text(.10, .95, "SPHEREx DR1  /  FIT QUALITY", fontsize=10,
             color="#495676", fontweight="bold")
    fig.text(.10, .906, "Pixel flags near the target", fontsize=26,
             color="#182242", fontweight="bold")
    fig.text(.10, .868, "Exclusion flags affected 9 of 257 aperture pixels across 13 cutouts",
             fontsize=12, color="#36425f")
    fig.legend(handles=[
        Patch(color="#adc1ed", label="SOURCE only"),
        Patch(color="#b94709", label="Excluded flag"),
        Line2D([0], [0], color="none", marker="+", markeredgewidth=1.6,
               markeredgecolor="#b94709", label="TRANSIENT in aperture"),
        Line2D([0], [0], color="#182242", label="2.5-pixel aperture"),
    ], loc="lower center", bbox_to_anchor=(.51, .067), ncols=2,
        frameon=False, fontsize=10)
    fig.text(.10, .037, "Shown here are the original cutout and all three affected apertures. Axes are pixel indices.",
             fontsize=8.7, color="#495676")
    fig.savefig(ROOT / "flag-audit.png", dpi=180)
