"""Plot paired fiducial abundance from the archived CAMELS CV receipts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
receipt = json.loads((root / "cv-fiducial-receipt.json").read_text())
counts = {(record["suite"], record["seed"]): record["counts"]
          for record in receipt["records"]}
seeds = sorted(seed for suite, seed in counts if suite == "IllustrisTNG")
assert len(seeds) == 27 and all(("SIMBA", seed) in counts for seed in seeds)

with plt.rc_context({
    "font.family": "DejaVu Sans", "axes.spines.top": False,
    "axes.spines.right": False, "axes.labelcolor": "#142530",
    "text.color": "#142530", "axes.edgecolor": "#768a96",
    "xtick.color": "#344f5b", "ytick.color": "#344f5b",
    "font.size": 11, "axes.titlepad": 12,
}):
    figure, panels = plt.subplots(1, 2, figsize=(9, 5.55), layout="constrained")
    figure.get_layout_engine().set(h_pad=0.10)
    figure.suptitle("Galaxy counts in 27 phase-matched CAMELS pairs", fontsize=17,
                    fontweight="bold")
    figure.supxlabel(r"$z=0$  ·  $\sigma_8=0.8$  ·  one point per matched seed", fontsize=11)
    for index, panel in enumerate(panels):
        tng = [counts["IllustrisTNG", seed][index] for seed in seeds]
        simba = [counts["SIMBA", seed][index] for seed in seeds]
        lower, upper = min(tng + simba), max(tng + simba)
        pad = (upper - lower) * 0.08
        limits = (lower - pad, upper + pad)
        panel.plot(limits, limits, color="#91a2ad", linestyle="--", linewidth=1.25,
                   label="Equal counts")
        panel.scatter(tng, simba, color="#177595", alpha=0.82, s=45,
                      edgecolors="white", linewidths=0.6, zorder=2)
        panel.set(xlim=limits, ylim=limits, aspect="equal",
                  xlabel="IllustrisTNG count", ylabel="SIMBA count",
                  title=r"$M_\star \geq 10^{" + str(9 + index) + r"}\,h^{-1}M_\odot$")
        panel.legend(frameon=False, loc="upper left", fontsize=9)
    figure.savefig(root / "cv-paired-scatter.png", dpi=180, facecolor="white")
