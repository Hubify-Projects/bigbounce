"""Plot all six metadata-selected repeat differences from the archived receipt."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parent
data = json.loads((root / "paired-fit-receipt.json").read_text())["comparisons"]
assert len(data) == 6
difference = [trial["standardized_difference"] for trial in data]
position = np.arange(len(data))[::-1]
labels = [f"DESI …{trial['targetid'][-5:]} · {i%2+1}" for i, trial in enumerate(data)]
with plt.rc_context({"font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "text.color": "#182f3b",
                     "axes.labelcolor": "#182f3b", "font.size": 12}):
    fig, ax = plt.subplots(figsize=(8.4, 4.35), layout="constrained")
    ax.axvspan(-1, 1, color="#e4f1f5", zorder=0)
    ax.axvline(0, color="#516672", linewidth=1, zorder=1)
    ax.errorbar(difference, position, xerr=1, fmt="o", color="#207a93", capsize=4,
                markersize=7, linewidth=1.5, zorder=2)
    ax.set(xlim=(-3, 3), ylim=(-.65, 5.65), yticks=position, yticklabels=labels,
           xlabel="Signed repeat difference / diagonal-noise error")
    fig.suptitle("Six wavelength-matched SPHEREx repeat pairs", fontsize=17,
                 fontweight="bold")
    fig.supxlabel("Three public DESI galaxies · points show differences, bars show one diagonal-noise error",
                  fontsize=9.8, color="#415963")
    fig.savefig(root / "repeat-pairs.png", dpi=175, facecolor="white")
