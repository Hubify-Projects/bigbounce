"""Plot official SPHEREx wide detector rows and nominal yields on development targets."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
report = json.loads((ROOT / "results.json").read_text())
available = [row for row in report["results"] if "dr1_rows" in row]
if not available:
    raise ValueError("No downloaded spectra to plot")

fig, axes = plt.subplots(len(available), 1, figsize=(8, 1.46 * len(available) + 1.35),
                         sharex=True, squeeze=False, layout="constrained")
fig.suptitle("SPHEREx DR1 wide extraction yield", x=0.07, ha="left", fontsize=16, fontweight="bold")
for index, (ax, source) in enumerate(zip(axes[:, 0], available, strict=True)):
    bands = list(source["detectors"].values())
    bins = list(range(1, 7))
    ax.bar(bins, [d["rows"] for d in bands], color="#c7d6df", width=0.73, label="Returned DR1")
    ax.bar(bins, [d["usable"] for d in bands], color="#186578", width=0.73, label="Pass fixed mask")
    ax.set_title(f'DESI tile {source["tile"]} · {source["targetid"]}', loc="left", fontsize=10)
    ax.set_ylim(0, 1.12 * max(d["rows"] for s in available for d in s["detectors"].values()))
    ax.set_yticks([0, 25, 50])
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    if index == 0:
        ax.legend(loc="upper right", frameon=False, fontsize=9, ncols=2)
axes[-1, 0].set_xticks(bins, [f"D{b}" for b in bins])
axes[-1, 0].set_xlabel("SPHEREx detector")
fig.supylabel("Exposure rows")
fig.savefig(ROOT / "dr1-wide-yield.png", dpi=170, facecolor="white")
