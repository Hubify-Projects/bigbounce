"""Draw the six frozen development comparisons without pooling them."""

from argparse import ArgumentParser
import json
from pathlib import Path

import matplotlib.pyplot as plt

parser = ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
args = parser.parse_args()

receipt = Path(__file__).with_name("overlap-witness-cutout-results.json")
pairs = json.loads(receipt.read_text())["pairs"]
cells = sorted({(pair["tile"], pair["detector"]) for pair in pairs})
rows = {cell: index for index, cell in enumerate(cells)}
fig, ax = plt.subplots(figsize=(8.4, 4.1), layout="constrained")
fig.patch.set_facecolor("#f8fafc")
ax.set_facecolor("#f8fafc")
ax.axvspan(-1, 1, color="#e9edf3", zorder=0)
ax.axvline(0, color="#64748b", linewidth=1)
for band, label, marker, color, offset in (
    ("tight", "At least 90% overlap", "o", "#124576", -0.12),
    ("loose", "70% to below 90%", "D", "#b04b1b", 0.12),
):
    measurements = [pair for pair in pairs if pair["band"] == band and pair["both_fit"]]
    ax.scatter(
        [pair["standardized_difference"] for pair in measurements],
        [rows[pair["tile"], pair["detector"]] + offset for pair in measurements],
        color=color, marker=marker, s=72, label=label, zorder=2,
    )

ax.set_yticks(range(len(cells)), [f"Tile {tile} · D{detector}" for tile, detector in cells])
ax.invert_yaxis()
ax.set_xlim(-1.7, 1.7)
ax.set_ylim(len(cells) - 0.55, -0.5)
ax.set_xlabel("Later minus earlier amplitude / combined diagonal error")
ax.set_title("Six SPHEREx repeat measurements", loc="left", fontsize=16, pad=12)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncols=2, frameon=False)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.tick_params(axis="y", length=0)
fig.savefig(args.output, dpi=170)
