"""Plot the model-shape and observed-score comparisons for the same 58 draws."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
for name in ("transfer", "planck", "output"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
model = json.loads(args.transfer.read_text())["records"]
planck = {r["draw_id"]: r["cases"][1]["evolving_minus_constant"]
          for r in json.loads(args.planck.read_text())["scores"]}
mass = np.array([r["log10_mass_eV"] for r in model])
scale = np.array([r["reionization_2_20"]["EB"]["scale"] for r in model])
score = np.array([planck[r["draw_id"]] for r in model])
canvas = "#f5f7fa"
fig, (left,right) = plt.subplots(1,2,figsize=(9.5,4.5),layout="constrained",facecolor=canvas)
for ax in (left,right):
    ax.set_facecolor(canvas)
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",color="#bdc8d4",alpha=.45)
    ax.set_xlabel(r"$\log_{10}(m_a / \mathrm{eV})$")
left.axhline(1,linestyle="--",color="#55687c",lw=1.2)
left.scatter(mass,scale,s=23,c="#236c91",edgecolors=canvas,linewidths=.3,zorder=2)
left.set_title("Predicted large-angle polarization",loc="left",fontweight="bold")
left.set_ylabel(r"$EB$ amplitude relative to constant rotation")
left.set_ylim(-.03,1.04)
left.text(-30.04, .91, r"$\ell=2$–$20$",fontsize=9,ha="right")
right.axhline(0,linestyle="--",color="#55687c",lw=1.2)
right.scatter(mass,score,s=23,c="#a24730",edgecolors=canvas,linewidths=.3,zorder=2)
right.set_title("Fit to Planck PR4 low multipoles",loc="left",fontweight="bold")
right.set_ylabel(r"$\Delta(-2\log L + \mathrm{prior\ penalty})$")
right.set_ylim(-.344,.022)
right.text(-30.04,-.036,r"$\ell=2$–$30$",fontsize=9,ha="right")
fig.suptitle("Time-dependent axion rotation changes the large-angle template",
             x=.008,ha="left",fontsize=14,fontweight="bold")
fig.savefig(args.output,dpi=180,facecolor=canvas)
