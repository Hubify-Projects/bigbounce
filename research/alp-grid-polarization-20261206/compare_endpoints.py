"""Compare the fitted and reference rotation tests while retaining separate probe scores."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np


def read(path):
    return json.loads(Path(path).read_text())


def match():
    parent = Path("../alp-joint-family-scan")
    coverage = read("endpoint-coverage.json")
    endpoints = {r["tag"]:r for r in read("endpoint-summary.json")["endpoints"]}
    transfers = {r["tag"]:r for r in read("endpoints-refined/result.json")["records"]}
    reference = {r["tag"]:r for r in read("summary.json")["reference"]}
    if set(endpoints) != set(coverage["profiled"]) or set(transfers) != set(endpoints):
        raise ValueError("Endpoint figures must match eligible profiles")
    gravity = read(parent/"first-pass-summary.json")
    pairs = []
    for i,survey in enumerate(gravity):
        for p in survey["points"]:
            tag = p["tag"]
            if tag not in endpoints:
                continue
            endpoint = endpoints[tag]
            origin = reference[tag.split("-",1)[1]]
            expected = read(parent/"profiles"/f"{tag}.json")["result"]["fits"]["with_lensing"]
            if not p["eligible"] or transfers[tag]["parameters"] != expected["fit_parameters"]:
                raise ValueError("Polarization transfer did not use the accepted gravity endpoint")
            if endpoint["coupling"] != origin["coupling"]:
                raise ValueError("Physical coupling changed between cosmologies")
            pairs.append({"survey":survey["survey"],"tag":tag,"log10_mass_eV":p["log10_mass_eV"],
                          "angle_rad":p["angle_rad"], "gravity_delta_chi2":p["delta_high"],
                          "reference":origin,"fitted":endpoint,
                          "fitted_rotation_difference_deg":endpoint["beta_recombination_deg"]-endpoint["beta_z_7_7_deg"],
                          "reference_rotation_difference_deg":origin["beta_recombination_deg"]-origin["beta_z_7_7_deg"]})
    return pairs, coverage


def plot(pairs):
    fig, ax = plt.subplots(figsize=(8,4.7),layout="constrained")
    surveys = {"Pantheon+":("Corrected Pantheon+","#255976","o"),
               "DES-Dovekie":("DES-Dovekie","#a44c35","D")}
    for survey,(label,color,marker) in surveys.items():
        rows = [row for row in pairs if row["survey"]==survey]
        x = [r["fitted_rotation_difference_deg"] for r in rows]
        y = [r["gravity_delta_chi2"] for r in rows]
        if survey == "Pantheon+":
            ax.scatter(x,y,label=label,marker=marker,s=139,facecolors="none",
                       edgecolors=color,linewidths=1.5,zorder=3)
        else:
            ax.scatter(x,y,label=label,marker=marker,s=44,c=color,
                       edgecolors="white",linewidths=.5,zorder=4)
        if survey=="DES-Dovekie":
            for row, xx, yy in zip(rows,x,y,strict=True):
                if row["log10_mass_eV"] >= -31.:
                    ax.annotate(f"$10^{{{row['log10_mass_eV']:g}}}$ eV",(xx,yy),
                                xytext=(-53,6),textcoords="offset points")
    ax.axhline(0,color="#687984",linestyle="--",linewidth=.9)
    ax.set_xlabel("Rotation at recombination minus rotation at z=7.7 (degrees)")
    ax.set_ylabel(r"Gravity-fit $\Delta\chi^2$ vs flat $\Lambda$CDM")
    ax.set_title("Late polarization evolution and the joint gravity fit",loc="left",fontweight="bold")
    ax.legend(loc="upper left",frameon=False)
    ax.spines[["top","right"]].set_visible(False)
    fig.savefig("fitted-endpoints.png",dpi=175,facecolor="white")


if __name__=="__main__":
    pairs,coverage=match()
    Path("endpoint-comparison.json").write_text(json.dumps({"pairs":pairs,"coverage":coverage},indent=2,allow_nan=False)+"\n")
    plot(pairs)
    for p in pairs:
        fitted,reference = p["fitted"],p["reference"]
        delta = fitted["planck"]["0.0"]-reference["planck"]["0.0"]
        print(p["tag"], f"gravity={p['gravity_delta_chi2']:+.6f}",
              f"rotation={p['fitted_rotation_difference_deg']:.6f}",f"shift_in_Planck_pair={delta:+.6f}")
