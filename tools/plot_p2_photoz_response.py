"""Plot the archived and windowed real-space C15 nuisance ladders."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt

labels = ["Both fixed", "Projection free", "30% response prior", "Both free"]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("receipt", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
data = json.loads(args.receipt.read_text())
archived = data["original"]["absolute_fiducial_over_sigma"]
windowed = data["windowed_differentiated_leg"]["absolute_fiducial_over_sigma"]

fig, ax = plt.subplots(figsize=(8.4, 4.5), layout="constrained")
fig.patch.set_facecolor("#f5f5ed")
ax.set_facecolor("#f5f5ed")
ax.set_title("Photo-z smearing changes the forecast", loc="left", fontsize=18, pad=14)
for y, before, after in zip(range(4), archived, windowed, strict=True):
    ax.hlines(y, after, before, color="#899490", linewidth=2)
ax.scatter(archived, range(4), color="#874520", marker="o", s=80, label="Archived derivative", zorder=3)
ax.scatter(windowed, range(4), color="#155765", marker="D", s=70, label="Windowed derivative", zorder=4)
ax.set_yticks(range(4), labels, fontsize=13)
ax.set_xlabel("Conditional signal / uncertainty (σ)", fontsize=13)
ax.set_xlim(0, 3.8)
ax.set_ylim(3.5, -0.5)
ax.axvline(1, color="#7b8481", linestyle=":", linewidth=1)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.tick_params(axis="both", labelsize=12)
ax.tick_params(axis="y", length=0, pad=12)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncols=2, frameon=False, fontsize=12)
fig.savefig(args.output, dpi=160)
