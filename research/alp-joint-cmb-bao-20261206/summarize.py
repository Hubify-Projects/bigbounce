"""Report CMB–BAO tradeoffs from common-data joint profiles."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

p=argparse.ArgumentParser(description=__doc__)
for name in ("cmb_only_native","joint","joint_native","joint_precision","output","figure"):
    p.add_argument(name,type=Path)
p.add_argument("--alternate",type=Path)
args=p.parse_args()

def rows(path,field):
    return {r["draw_id"]:r for r in json.loads(path.read_text())[field]}

initial=rows(args.cmb_only_native,"checks")
smooth=rows(args.joint,"results")
native=rows(args.joint_native,"checks")
precision=rows(args.joint_precision,"checks")
assert initial.keys()==smooth.keys()==native.keys()==precision.keys()
assert len(native)==5 and list(native)[0] is None
alternate=rows(args.alternate,"results") if args.alternate else {}

def components(row):
    return row["native_cmb"]["score"],row["bao_dr2"]["score"]


models=[]
for draw,check in native.items():
    start=np.asarray(components(initial[draw]))
    end=np.asarray(components(check))
    reference=np.asarray(components(native[None]))
    before=start-components(initial[None])
    after=end-reference
    hi=np.asarray(components(precision[draw]))-components(precision[None])
    assert end.sum()<=start.sum()+.06
    row=smooth[draw]
    assert row["local_convergence"]
    one={
        "draw_id":draw,"h0_at_joint_fit":row["fit_parameters"]["H0"],
        "cmb_score_at_joint_fit":end[0],"bao_score_at_joint_fit":end[1],
        "cmb_change_within_model":end[0]-start[0],
        "bao_change_within_model":end[1]-start[1],
        "bao_penalty_at_cmb_fit":before[1],
        "cmb_penalty_at_joint_fit":after[0],
        "bao_penalty_at_joint_fit":after[1],
        "total_penalty_at_joint_fit":after.sum(),
        "total_penalty_at_higher_resolution_same_cosmology":hi.sum(),
        "bao_penalty_at_higher_resolution_same_cosmology":hi[1],
    }
    if draw in alternate:
        other=alternate[draw]
        assert other["local_convergence"]
        one["smooth_joint_score_difference_from_alternate_start"]=float(
            other["joint_smooth_score"]-row["joint_smooth_score"])
        one["h0_difference_from_alternate_start"]=float(
            other["fit_parameters"]["H0"]-row["fit_parameters"]["H0"])
    models.append(one)
report={"models":models,
        "max_joint_delta_change_at_higher_resolution":max(abs(
             r["total_penalty_at_joint_fit"]-r["total_penalty_at_higher_resolution_same_cosmology"]) for r in models)}
args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")

labels=["ΛCDM" if r["draw_id"] is None else str(r["draw_id"]) for r in models]
y=np.arange(len(models))
fig,(left,right)=plt.subplots(1,2,figsize=(10,4.3),sharey=True,layout="constrained")
for delta,offset,label,color in (
    ("bao_penalty_at_cmb_fit",-.14,"At CMB fit","#9d6b28"),
    ("bao_penalty_at_joint_fit",.14,"At joint fit","#46714f"),
):
    left.barh(y+offset,[r[delta] for r in models],height=.25,label=label,color=color)
left.legend(frameon=False,loc="lower right")
left.set(title="DESI distance penalty before and after refit",xlabel="BAO score minus ΛCDM")
for delta,offset,label,color in (
    ("cmb_penalty_at_joint_fit",-.14,"CMB","#28536b"),
    ("total_penalty_at_joint_fit",.14,"Joint total","#5e477c"),
):
    right.barh(y+offset,[r[delta] for r in models],height=.25,label=label,color=color)
right.legend(frameon=False,loc="lower right")
right.set(title="Score penalty at the joint fit",xlabel="Score minus ΛCDM")
for ax in (left,right):
    ax.axvline(0,lw=.8,color="black",alpha=.45)
    ax.grid(axis="x",alpha=.2)
    ax.set_yticks(y,labels)
left.invert_yaxis()
fig.savefig(args.figure,dpi=170)
