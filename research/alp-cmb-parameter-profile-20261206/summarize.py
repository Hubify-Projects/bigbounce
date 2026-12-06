"""Summarize native CMB scores and independent BAO checks for selected draws."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

p=argparse.ArgumentParser(description=__doc__)
for field in ("profile","baseline_native","higher_native","output","figure"):
    p.add_argument(field,type=Path)
args=p.parse_args()
primary=json.loads(args.profile.read_text())["results"]
baseline=json.loads(args.baseline_native.read_text())["checks"]
refined=json.loads(args.higher_native.read_text())["checks"]
assert primary[0]["draw_id"] is None and len(primary)>=3
assert [r["draw_id"] for r in primary]==[r["draw_id"] for r in baseline]==[r["draw_id"] for r in refined]
summary=[]
for fit,base,high in zip(primary,baseline,refined,strict=True):
    rec={
        "draw_id":fit["draw_id"],"fit_h0":fit["fit_parameters"]["H0"],
        "theta_star_100":fit["100_theta_star"],"r_drag_mpc":fit["rdrag_mpc"],
        "cmb_delta_score_native_at_profiled_parameters":base["native_cmb"]["score"]-baseline[0]["native_cmb"]["score"],
        "cmb_delta_score_higher_resolution_at_same_cosmology":high["native_cmb"]["score"]-refined[0]["native_cmb"]["score"],
        "bao_dr2_score_at_cmb_fit":base["bao_dr2"]["score"],
        "bao_dr2_delta_score_at_cmb_fit":base["bao_dr2"]["score"]-baseline[0]["bao_dr2"]["score"],
        "bao_dr2_score_change_at_higher_resolution":high["bao_dr2"]["score"]-base["bao_dr2"]["score"],
        "last_local_iteration":fit["trials"][-1],
    }
    summary.append(rec)
stats={
    "scope":"Six physical CMB parameters and two calibrations fit for each selected history. "
            "Native SRoll2 readback and recalibration. BAO distances evaluated only after fitting CMB.",
    "models":summary,
    "max_relative_cmb_score_shift_at_higher_resolution":
        max(abs(r["cmb_delta_score_native_at_profiled_parameters"]-r["cmb_delta_score_higher_resolution_at_same_cosmology"])
            for r in summary),
    "max_absolute_bao_score_shift_at_higher_resolution":
        max(abs(r["bao_dr2_score_change_at_higher_resolution"]) for r in summary),
}
args.output.write_text(json.dumps(stats,indent=2,allow_nan=False)+"\n")
fig,axes=plt.subplots(1,2,figsize=(9,4),sharey=True,layout="constrained")
labels=["ΛCDM" if r["draw_id"] is None else str(r["draw_id"]) for r in summary]
y=np.arange(len(labels))
for ax,key,title,color in (
    (axes[0],"cmb_delta_score_native_at_profiled_parameters","Fitted CMB","#23536e"),
    (axes[1],"bao_dr2_delta_score_at_cmb_fit","DESI DR2 BAO at the CMB fit","#986025"),
):
    value=[r[key] for r in summary]
    ax.barh(y,value,color=color,alpha=.82)
    ax.axvline(0,color="black",alpha=.45,lw=.9)
    ax.set(title=title,xlabel="Score minus ΛCDM",yticks=y,yticklabels=labels)
    ax.grid(axis="x",alpha=.2)
axes[0].invert_yaxis()
fig.suptitle("Conditional ALP fits and an out-of-fit distance test")
fig.savefig(args.figure,dpi=180)
