"""Join the transfer results and scores by explicit draw identifiers."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np


def read(directory, file, key):
    return json.loads((directory / file).read_text())[key]


def join(path):
    act = {r["draw_id"]:r for r in read(path,"act.json","records")}
    planck = {r["draw_id"]:r for r in read(path,"planck.json","scores")}
    shapes = {r["draw_id"]:r for r in read(path,"act-shape.json","results")}
    records = read(path,"result.json","records")
    if set(act) != set(planck) or set(act) != set(shapes) or set(act) != {r["draw_id"] for r in records}:
        raise ValueError("Polarization record identifiers differ")
    return {r["tag"]:{
        "tag":r["tag"],"coupling":r["coupling"],
        "log10_mass_eV":r["log10_mass_eV"],
        "beta_recombination_deg":r["beta_at_fiducial_peak_deg"],
        "beta_z_7_7_deg":r["beta_at_z_7_7_deg"],
        "act":{k:v["evolving_minus_constant"] for k,v in act[r["draw_id"]]["fits"].items()},
        "planck":{str(v["angle_deg"]):v["evolving_minus_constant"] for v in planck[r["draw_id"]]["cases"]},
        "act_profiled_shape_delta_chi2":shapes[r["draw_id"]]["profiled_shape_delta_chi2"],
        "signed_controls":r["signed_controls"],
    } for r in records}


def validated(primary, high):
    first, precise = join(primary), join(high)
    if set(first)!=set(precise):
        raise ValueError("Precision readback evaluated different histories")
    rows = []
    for tag, row in first.items():
        check = precise[tag]
        act_error = max(abs(row["act"][key]-v) for key,v in check["act"].items())
        planck_error = max(abs(row["planck"][key]-v) for key,v in check["planck"].items())
        if act_error >= 1.e-4 or planck_error >= 1.e-3 or row["coupling"] != check["coupling"]:
            raise ValueError(f"Failed numerical readback {tag}: {act_error}, {planck_error}")
        rows.append({**check,"largest_act_accuracy_difference":act_error,
                     "largest_planck_accuracy_difference":planck_error,
                     "signed_controls":row["signed_controls"]})
    return rows


def plot(rows, path):
    fig, (rotation, planck) = plt.subplots(1,2,figsize=(9.4,4.3),layout="constrained",sharey=True)
    vertical = np.arange(len(rows))
    labels=[f"{p['log10_mass_eV']:g}   ·   C={p['coupling']:.1f}" for p in rows]
    for key,name,color,marker in (("beta_recombination_deg","Recombination","#273f70","o"),
                                  ("beta_z_7_7_deg","At z=7.7","#a64c32","D")):
        rotation.scatter([r[key] for r in rows],vertical,label=name,color=color,marker=marker,s=36)
    rotation.set_yticks(vertical,labels)
    rotation.invert_yaxis()
    rotation.set_ylabel(r"$\log_{10}(m/\mathrm{eV})$ and coupling coefficient")
    rotation.set_xlabel("Homogeneous rotation (degrees)")
    rotation.legend(loc="lower center",bbox_to_anchor=(.5,-.30),ncol=2,frameon=False,fontsize=8)
    cases=("-0.1","0.0","0.1")
    for i,row in enumerate(rows):
        scores = [row["planck"][key] for key in cases]
        planck.hlines(i,min(scores),max(scores),color="#89949f",linewidth=2)
        planck.scatter(scores[1],i,color="#273f70",s=36)
    planck.axvline(0,color="#717b83",linestyle="--",linewidth=.9)
    planck.set_xlabel(r"Planck score change $\Delta\chi^2$ (evolving minus constant)")
    for ax in (rotation,planck):
        ax.spines[["top","right","left"]].set_visible(False)
        ax.tick_params(axis="y",length=0)
    fig.suptitle("Does late ALP rotation change the polarization score?",fontsize=13,fontweight="bold")
    fig.savefig(path,dpi=175,facecolor="white")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--modes",nargs="+",default=["controls","reference"])
    parser.add_argument("--figure",type=Path)
    args = parser.parse_args()
    payload = {name:validated(Path(name),Path(f"{name}-refined")) for name in args.modes}
    args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
    if args.figure:
        plot(payload["reference"],args.figure)
    for mode,rows in payload.items():
        print(mode,"profiles",len(rows),"max ACT",max(abs(x) for r in rows for x in r["act"].values()),
              "max Planck",max(abs(x) for r in rows for x in r["planck"].values()),
              "max profiled ACT shape",max(r["act_profiled_shape_delta_chi2"] for r in rows))
