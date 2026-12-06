"""Compare paired local profiles and separate the frozen reconstruction term from refitting."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

COMPONENTS = ("CMB","BAO","SN","lensing")

def vector(row, fit, resolution=-1):
    e = row["fits"][fit]["evaluations"][resolution]
    return np.array([e[key] for key in COMPONENTS])

def compare_pair(lcdm, alp, resolution=-1):
    base = vector(alp,"without_lensing",resolution) - vector(lcdm,"without_lensing",resolution)
    fit = vector(alp,"with_lensing",resolution) - vector(lcdm,"with_lensing",resolution)
    old_total = float(sum(base[:3]))
    new_total = float(sum(fit))
    frozen_lens = float(base[3])
    delta_refit = new_total - (old_total + frozen_lens)
    return {
        "without_lensing_delta_chi2":old_total,
        "frozen_lensing_delta_chi2":frozen_lens,
        "with_lensing_delta_chi2":new_total,
        "relative_change_from_refitting":delta_refit,
        "with_lensing_components":dict(zip(COMPONENTS,fit.tolist(),strict=True)),
    }

p = argparse.ArgumentParser(description=__doc__)
for name in ("primary","alternate","summary","image"):
    p.add_argument(name,type=Path)
a = p.parse_args()
main, alt = [json.loads(f.read_text()) for f in (a.primary,a.alternate)]
assert main["input_sha256"]==alt["input_sha256"]
key = lambda row:(row["survey"],row["draw_id"])
lookup = {key(r):r for r in alt["results"]}
assert len(main["results"])==len(lookup)==4
assert all(fit["converged"] for data in (main, alt) for r in data["results"] for fit in r["fits"].values())
for data in (main,alt):
    for row in data["results"]:
        for fit in row["fits"].values():
            final = fit["trace"][-1]
            if final["largest_step"] >= .8*final["radius"]:
                raise ValueError("Final proposal is still near the trust-region boundary")

summary = {}
for lcdm, alp in zip(main["results"][::2],main["results"][1::2],strict=True):
    survey=lcdm["survey"]
    assert alp["survey"]==survey and lcdm["draw_id"] is None and alp["draw_id"]==17751
    name = "Corrected Pantheon+" if survey=="Pantheon+" else survey
    numerical=compare_pair(lcdm,alp,0)
    alternate=compare_pair(lookup[key(lcdm)],lookup[key(alp)])
    high=compare_pair(lcdm,alp)
    for side in ("without_lensing_delta_chi2","with_lensing_delta_chi2"):
        assert abs(numerical[side]-high[side]) < .08
        assert abs(alternate[side]-high[side]) < .06
    summary[name]={**high,"lower_accuracy":numerical,"alternate_start":alternate}
a.summary.write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")

fig,ax=plt.subplots(figsize=(8.5,3.8))
y=np.arange(len(summary))
styles=[("without_lensing_delta_chi2","Fit without reconstruction","#27627b","o",-.16),
        ("with_lensing_delta_chi2","Fit including reconstruction","#ad4933","D",.16)]
for field,name,color,marker,offset in styles:
    vals=[item[field] for item in summary.values()]
    ax.scatter(vals,y+offset,color=color,marker=marker,s=55,label=name,zorder=3)
    for x,yy in zip(vals,y+offset,strict=True):
        ax.annotate(f"{x:+.2f}",(x,yy),textcoords="offset points",xytext=(8,0),
                    va="center",color=color)
ax.axvline(0,color="#687480",linestyle="--",linewidth=1)
ax.set_yticks(y,list(summary))
ax.set_ylim(-.45,1.45)
ax.invert_yaxis()
ax.set_xlabel(r"Joint $\Delta\chi^2$ (ALP draw 17751 minus flat $\Lambda$CDM)")
ax.set_title("How the lensing reconstruction changes the fit difference",loc="left",fontsize=13,fontweight="bold",pad=14)
ax.spines[["top","right","left"]].set_visible(False)
ax.tick_params(axis="y",length=0)
ax.legend(loc="lower center",bbox_to_anchor=(.5,-.43),ncol=2,frameon=False)
fig.subplots_adjust(left=.26,right=.97,top=.84,bottom=.29)
fig.savefig(a.image,dpi=175,facecolor="white")
