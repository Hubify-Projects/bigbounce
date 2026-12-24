"""Show directional pass counts in the six-detector neighbor test."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
rows = json.loads((ROOT / "detector-response.json").read_text())
fig, axes = plt.subplots(1, 2, figsize=(8, 4.6), sharey=True, layout="constrained")
fig.suptitle("Does neighbor leakage stay below 0.25 fit errors?", fontweight="bold")
for ax, model in zip(axes, ("constant", "plane"), strict=True):
    counts = [[trial["passes"] for trial in row["summary"][model] if trial["radius"] >= 2]
              for row in rows]
    im = ax.imshow(counts, cmap="YlGnBu", vmin=0, vmax=8, aspect="auto")
    for y, detector in enumerate(counts):
        for x, count in enumerate(detector):
            ax.text(x, y, f"{count}/8", ha="center", va="center",
                    color="white" if count >= 5 else "#14232f", fontweight="bold")
    ax.set(title=f"{model.capitalize()} background", xticks=[0, 1, 2],
           xticklabels=["2", "2.5", "3"], xlabel="Offset (native pixels)",
           yticks=range(6), yticklabels=[f'D{row["detector"]}' for row in rows])
axes[0].set_ylabel("SPHEREx detector")
fig.colorbar(im, ax=axes, label="Directions that pass", ticks=[0, 2, 4, 6, 8])
fig.savefig(ROOT / "six-detector-response.png", facecolor="white", dpi=170)
