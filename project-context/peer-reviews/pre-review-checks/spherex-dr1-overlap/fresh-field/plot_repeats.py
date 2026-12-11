"""Plot repeated flux differences against the approximate bandpass match."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
results = json.loads((ROOT / "repeat-results.json").read_text())
colors = ("#15667b", "#885316", "#6a4794", "#28633f")
fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
ax.axhspan(-1, 1, color="#eef3f5")
ax.axhline(0, color="#64737b", linewidth=1)
ax.axvline(0.9, color="#64737b", linestyle="--", linewidth=1)
for color, target in zip(colors, results["targets"], strict=True):
    pairs = [p for p in target["pairs"] if p["standardized_later_minus_earlier"] is not None]
    target_name = str(target["targetid"])[-5:]
    label = f'Tile {target["tile"]} · …{target_name} ({len(pairs)})'
    ax.scatter([p["overlap"] for p in pairs],
               [p["standardized_later_minus_earlier"] for p in pairs],
               label=label, color=color, s=28, alpha=0.88)
ax.set(xlim=(0.69, 1.01), ylim=(-3, 3), xlabel="Bandpass interval overlap (intersection / union)",
       ylabel="Later minus earlier flux / combined reported error")
ax.set_title("Repeated SPHEREx DR1 measurements", loc="left", fontweight="bold")
ax.legend(loc="upper left", ncols=2, fontsize=8.5, frameon=False)
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(ROOT / "repeat-residuals.png", dpi=170, facecolor="white")
