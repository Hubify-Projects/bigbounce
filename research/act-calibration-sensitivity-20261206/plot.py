"""Plot the measured common-prior sensitivity and uncertainty."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("released", type=Path)
parser.add_argument("independent", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
released = json.loads(args.released.read_text())
direct = json.loads(args.independent.read_text())
canvas = "#f5f7f9"
colors = ["#235478", "#b24a2f"]
fig, (left, right) = plt.subplots(
    1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1.25, 1]},
    facecolor=canvas, layout="constrained",
)
scenarios = ["uniform_minus_50_mdeg", "baseline", "uniform_plus_50_mdeg"]
cases = [
    ("Released fit", {"baseline": released["baseline"], **released["refits"]}, "o"),
    ("Independent fit", direct, "x"),
]
for ax in (left, right):
    ax.set_facecolor(canvas)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#a0aebd", alpha=.35)
for idx, (label, fits, marker) in enumerate(cases):
    left.plot([-50, 0, 50],
              [1000*fits[scenario]["beta_deg"] for scenario in scenarios],
              marker=marker, markersize=7, color=colors[idx], label=label,
              linestyle="-" if idx == 0 else "--")
    sigmas = [fits["baseline"]["sigma_deg"], fits["add_uniform_50_mdeg_sigma"]["sigma_deg"]]
    right.bar(np.arange(2) + (idx-.5)*.30, np.array(sigmas)*1000, width=.29,
              color=colors[idx], label=label)
left.set_title("Shift the calibration prior means", loc="left", fontweight="bold")
left.set_xticks([-50, 0, 50])
left.set_xlabel("Common calibration shift (millidegrees)")
left.set_ylabel("Fitted sky rotation (millidegrees)")
left.legend(frameon=False, loc="upper right")
right.set_title("Add common calibration uncertainty", loc="left", fontweight="bold")
right.set_xticks([0, 1], ["Baseline", "+50 mdeg\ncommon uncertainty"])
right.set_ylabel("Fitted rotation standard error (millidegrees)")
right.set_ylim(0, 102)
fig.suptitle("ACT DR6 sky rotation is sensitive to absolute calibration",
             x=.008, ha="left", fontweight="bold", fontsize=15)
fig.savefig(args.output, dpi=190, facecolor=canvas)
