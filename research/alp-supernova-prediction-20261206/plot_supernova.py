"""Plot fixed-fit supernova score contrasts and conditional noise scales."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("results", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
record = json.loads(args.results.read_text())
surveys = list(record["survey_rows"])
trainings = [("cmb", "CMB fit", "#255681"), ("cmb_bao", "CMB + BAO fit", "#a33b26")]
draws = [78555, 91551, 8244, 17751]
fig, axes = plt.subplots(1, 2, figsize=(10.1, 4.4), sharex=True, sharey=True)
for axis, survey in zip(axes, surveys, strict=True):
    axis.axvline(0, color="#62707d", linewidth=.9, linestyle="--")
    for i, (group, label, color) in enumerate(trainings):
        rows = {row["draw_id"]: row["evaluations"][-1]["surveys"][survey]
                for row in record["training"][group]}
        axis.errorbar([rows[draw]["chi2_minus_lcdm"] for draw in draws],
                      [y + (-.13 if i == 0 else .13) for y in range(len(draws))],
                      xerr=[rows[draw]["fixed_prediction_noise_sd"] for draw in draws],
                      label=label, color=color, fmt="o", capsize=3, markersize=5.5, linewidth=1.2)
    axis.set_title(survey, fontweight="bold", loc="left")
    axis.set_yticks(range(len(draws)), [str(draw) for draw in draws])
    axis.set_xlabel(r"Supernova $\Delta\chi^2$ vs. $\Lambda$CDM")
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.tick_params(axis="y", length=0)
axes[0].invert_yaxis()
axes[0].set_ylabel("Fixed ALP draw")
fig.suptitle("Supernova prediction with cosmology held fixed", x=.115, ha="left", y=.98, fontsize=15, fontweight="bold")
fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2,
           frameon=False, bbox_to_anchor=(.5, .07))
fig.text(.5, .025, "Bars show the conditional score noise for fixed predictions and the released covariance.",
         ha="center", fontsize=9)
fig.subplots_adjust(top=.80, bottom=.24, left=.13, right=.97, wspace=.13)
fig.savefig(args.output, dpi=180, facecolor="white")
