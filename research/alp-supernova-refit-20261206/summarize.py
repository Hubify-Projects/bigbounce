"""Compare the two local profiles for each separately included supernova release."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
for name in ("primary", "alternate", "high", "output", "plot"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
primary, alternate = [json.loads(path.read_text()) for path in (args.primary, args.alternate)]
assert primary["input_sha256"] == alternate["input_sha256"]
keys = lambda row: (row["survey"], row["draw_id"])
runs = {keys(row): row for row in primary["results"]}
replicate = {keys(row): row for row in alternate["results"]}
assert runs.keys() == replicate.keys() and len(runs) == 6
assert all(row["converged"] for row in (*runs.values(), *replicate.values()))
high = {keys(row): row for row in json.loads(args.high.read_text())}
assert high.keys() == runs.keys()
probes = ("CMB", "BAO", "SN")
summary = {}
for survey, draw in runs:
    if draw is None:
        continue
    lcdm = runs[survey, None]
    alp = runs[survey, draw]
    diff = lambda a,b: np.array([a[key] - b[key] for key in probes])
    native = diff(high[survey, draw], high[survey, None])
    medium = diff(alp["evaluations"][-1], lcdm["evaluations"][-1])
    normal = diff(alp["evaluations"][0], lcdm["evaluations"][0])
    alt = diff(replicate[survey, draw]["evaluations"][-1], replicate[survey, None]["evaluations"][-1])
    frozen = np.array(alp["initial_smooth_scores"]) - lcdm["initial_smooth_scores"]
    summary[survey] = {
        "supernova_rows":alp["supernova_rows"], "joint_chi2_difference":float(native.sum()),
        "component_chi2_differences":dict(zip(probes,native.tolist(),strict=True)),
        "frozen_chi2_difference_on_smooth_search":float(frozen.sum()),
        "frozen_supernova_chi2_difference":float(frozen[-1]),
        "joint_chi2_difference_lower_resolution":float(normal.sum()),
        "joint_chi2_difference_medium_resolution":float(medium.sum()),
        "joint_chi2_difference_alternate_start":float(alt.sum()),
        "lcdm_h0":lcdm["fit_parameters"]["H0"], "alp_h0":alp["fit_parameters"]["H0"],
    }
args.output.write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")

labels = ["Pantheon+", "DES-SN5YR v1.2", "DES-Dovekie"]
colors = ["#255681", "#82601d", "#ad4330"]
fig, axis = plt.subplots(figsize=(8.9,4.1))
levels = np.arange(len(labels))
for i,(probe,color) in enumerate(zip(probes,colors,strict=True)):
    axis.barh(levels+(i-1)*.16,[summary[label]["component_chi2_differences"][probe] for label in labels],
              height=.135,color=color,label={"CMB":"CMB","BAO":"BAO","SN":"Supernovae"}[probe])
axis.scatter([summary[label]["joint_chi2_difference"] for label in labels],levels-.36,color="#1c2630",
             marker="D",s=28,label="Joint total",zorder=3)
axis.axvline(0,color="#75818e",linewidth=.9,linestyle="--",zorder=0)
axis.set_yticks(levels,labels)
axis.set_ylim(-.56,2.46)
axis.invert_yaxis()
axis.tick_params(axis="y",length=0)
axis.set_xlabel(r"$\Delta\chi^2$ (ALP draw 17751 minus flat $\Lambda$CDM)")
axis.set_title("How the supernova release changes the joint fit",loc="left",fontsize=14,fontweight="bold",pad=15)
axis.spines[["top","right","left"]].set_visible(False)
axis.legend(loc="upper center",bbox_to_anchor=(.5,-.20),ncol=4,frameon=False)
fig.subplots_adjust(left=.23,right=.965,bottom=.26,top=.84)
fig.savefig(args.plot,dpi=180,facecolor="white")
