"""Render the paired CAMELS abundance-response control from retained results."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
tng = json.loads((root / "illustristng/step-sensitivity.json").read_text())
simba = json.loads((root / "simba/range-result.json").read_text())
assert tng["sigma8"] == simba["sigma8"]
assert tng["seed"] == simba["seed"] == 67
models = [
    ("IllustrisTNG", "#266d85", tng),
    ("SIMBA", "#9b4c3c", simba),
]
fig, (counts, slopes) = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
fig.suptitle(r"Galaxy abundance response changes with the $\sigma_8$ step and simulation model",
             fontsize=15, weight="bold")
cut_labels = [r"$10^9\,M_\odot/h$", r"$10^{10}\,M_\odot/h$"]
for label, color, model in models:
    for index, (marker, style) in enumerate([("o", "-"), ("s", "--")]):
        row = model["results"][index]
        midpoint = row["counts"][2]
        counts.plot(model["sigma8"], [count / midpoint for count in row["counts"]],
                    label=f"{label}, {cut_labels[index]}", color=color,
                    marker=marker, linestyle=style, linewidth=2)
counts.axhline(1, color="#888888", linewidth=1, linestyle=":")
counts.set(xlabel=r"$\sigma_8$", ylabel=r"Abundance relative to the $\sigma_8=0.8$ catalog",
           title="Fixed stellar-mass cuts")
counts.set_xticks(tng["sigma8"])
counts.legend(fontsize=8, frameon=False)
for i, (label, color, model) in enumerate(models):
    for j, row in enumerate(model["results"][:2]):
        x = j + (i - 0.5) * 0.28
        slopes.plot([x, x], [row["narrow"], row["wide"]], color=color, linewidth=2)
        slopes.scatter([x, x], [row["narrow"], row["wide"]], s=48,
                       facecolors=["white", color], edgecolors=color, linewidths=2,
                       label=label if j == 0 else None, zorder=3)
slopes.set_xticks([0, 1], cut_labels)
slopes.set(xlim=(-0.5, 1.5), ylabel=r"Finite-step $b_\phi$", title="Open: narrow step · filled: wide step")
slopes.legend(frameon=False)
for panel in (counts, slopes):
    panel.spines[["top", "right"]].set_visible(False)
fig.savefig(root / "step-sensitivity.png", dpi=180)
