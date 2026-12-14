"""Plot the measured worst-case leakage of an offset point source."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
receipt = json.loads((ROOT / "response.json").read_text())
fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
tolerance_errors = 10 * receipt["tolerance_fraction"]
ax.axhspan(0.1, tolerance_errors, color="#eaf4ed")
ax.axhline(tolerance_errors, color="#3f694a", linestyle="--",
           label="0.25-error tolerance")
for name, color, marker in (("constant", "#176879", "o"), ("plane", "#825098", "s")):
    rows = receipt["envelopes"][name]
    ax.plot([row["radius"] for row in rows],
            [10 * row["max_abs_fraction"] for row in rows],
            color=color, marker=marker, label=f"{name.capitalize()} background", linewidth=1.5)
ax.set(yscale="log", ylim=(0.1, 16), xlim=(-0.1, 3.1),
       xticks=[0, 0.5, 1, 1.5, 2, 2.5, 3],
       xlabel="Tested neighbor offset (native pixels)",
       ylabel="Largest injected bias (nominal fit errors)")
ax.set_title("Neighbor leakage in a single-source SPHEREx fit", loc="left", fontweight="bold")
ax.legend(loc="upper right", frameon=False)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", alpha=0.17)
fig.savefig(ROOT / "neighbor-response.png", dpi=170, facecolor="white")
