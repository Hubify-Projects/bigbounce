"""Plot overlap coverage and scatter from the archived repeat-sensitivity replay."""

import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np

source, destination = map(Path, sys.argv[1:])
report = json.loads(source.read_text())
detectors = report["matched_by_detector"]
comparison = report["matched_by_target_and_detector"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False,
                     "text.color": "#172538", "axes.labelcolor": "#172538", "axes.edgecolor": "#cbd5df",
                     "xtick.color": "#455568", "ytick.color": "#455568"})
fig, (coverage, scatter) = plt.subplots(1, 2, figsize=(10.4, 4.7), gridspec_kw={"width_ratios": [1.05, 1]})
fig.subplots_adjust(left=0.11, right=0.95, bottom=0.14, top=0.66, wspace=0.66)
fig.text(0.11, 0.91, "Wavelength overlap and repeat scatter", fontsize=21, weight="bold")
fig.text(0.11, 0.84, "SPHEREx development pilot · 68 mask-passing pairs across four targets", color="#455568")

high, low = "#245ba6", "#ad541e"
labels = ["Overlap ≥90%", "Overlap <90%"]
fig.legend(
    handles=[plt.Line2D([], [], marker="o", color=color, linestyle="None", label=label)
             for color, label in zip((high, low), labels)],
    loc="upper left", bbox_to_anchor=(0.11, 0.82), ncol=2, frameon=False, borderaxespad=0,
)

y = np.arange(6)
coverage.set_title("Pair counts by detector", loc="left", weight="bold", pad=12)
coverage.set_yticks(y, [f"D{number}" for number in range(1, 7)])
coverage.set_xlim(0, 17.5)
coverage.set_xticks([0, 5, 10, 15])
coverage.invert_yaxis()
for sample, color, shift in (("tight", high, -0.17), ("loose", low, 0.17)):
    counts = [detectors["strata"].get(str(n), {}).get(sample, {}).get("pairs", 0) for n in range(1, 7)]
    coverage.barh(y + shift, counts, height=0.30, color=color, zorder=3)
    for position, count in zip(y + shift, counts):
        coverage.text(count + 0.28, position, str(count), va="center", fontsize=9, color=color)
coverage.set_xlabel("Mask-passing pairs")

scatter.set_title("Standardized flux scatter", loc="left", weight="bold", pad=12)
scatter.set_yticks([0, 1, 2], ["Pooled\n68 pairs", "Common detectors\n26 pairs", "Common target × detector\n9 pairs"])
scatter.set_ylim(2.55, -0.55)
scatter.set_xlim(0.55, 1.3)
scatter.set_xticks([0.6, 0.8, 1, 1.2])
for sample, color, shift in (("tight", high, -0.14), ("loose", low, 0.14)):
    values = [detectors[sample]["pooled"]["rms"], detectors[sample]["standardized_rms"],
              comparison[sample]["standardized_rms"]]
    scatter.scatter(values, np.arange(3) + shift, color=color, s=46, zorder=3)
    for position, value in zip(np.arange(3) + shift, values):
        scatter.text(value + 0.023, position, f"{value:.3f}", va="center", fontsize=9, color=color)
scatter.set_xlabel("RMS in combined reported errors")
for axis in (coverage, scatter):
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#e0e7ef", linewidth=0.75)
    axis.tick_params(length=0)
fig.savefig(destination, dpi=170, facecolor="white")
