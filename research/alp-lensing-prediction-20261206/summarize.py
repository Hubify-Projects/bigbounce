"""Summarize the lensing score and isolate a free binned-amplitude diagnostic."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from act_dr6_lenslike import load_data

p = argparse.ArgumentParser(description=__doc__)
for name in ("nonlinear","linear","data","output","plot"):
    p.add_argument(name,type=Path)
a = p.parse_args()
main, linear = [json.loads(x.read_text()) for x in (a.nonlinear,a.linear)]
assert main["input_sha256"]==linear["input_sha256"]
loaded = load_data(main["variant"],ddir=str(a.data),lens_only=False,like_corrections=True,
                   nsims_act=792.,nsims_planck=400.,trim_lmax=2998)
observed = np.asarray(main["observed_bandpowers"])
assert np.array_equal(observed, loaded["data_binned_clkk"])
precision = loaded["cinv"]
lookup = {(r["training"],r["draw_id"]):r["evaluations"][0] for r in linear["results"]}


def amplitude_profile(evaluation):
    theory = np.asarray(evaluation["predicted_bandpowers"])
    amplitude = float((theory @ precision @ observed) / (theory @ precision @ theory))
    residual = observed - amplitude*theory
    return {"amplitude":amplitude,"chi2":float(residual @ precision @ residual)}


comparisons = []
for base, model in zip(main["results"][::2],main["results"][1::2],strict=True):
    name = base["training"]
    assert name == model["training"] and base["draw_id"] is None and model["draw_id"] == 17751
    high = model["evaluations"][-1]["chi2"]-base["evaluations"][-1]["chi2"]
    low = model["evaluations"][0]["chi2"]-base["evaluations"][0]["chi2"]
    alt = lookup[(name,17751)]["chi2"]-lookup[(name,None)]["chi2"]
    base_scale, model_scale = (amplitude_profile(x["evaluations"][-1]) for x in (base,model))
    comparisons.append({"training":name,"delta_chi2":high,"delta_chi2_default_accuracy":low,
        "delta_chi2_linear_model":alt,"lcdm_chi2":base["evaluations"][-1]["chi2"],
        "lcdm_binned_amplitude_control":base_scale,
        "alp_binned_amplitude_control":model_scale,
        "delta_chi2_after_binned_amplitude_profile":model_scale["chi2"]-base_scale["chi2"],
        "sigma8_lcdm":base["evaluations"][-1]["sigma8_z0"],
        "sigma8_alp":model["evaluations"][-1]["sigma8_z0"]})

a.output.write_text(json.dumps({"observed_bins_act_planck":[main["n_act_bins"],main["n_planck_bins"]],
    "comparisons":comparisons,"max_resolution_shift":max(abs(x["delta_chi2"]-x["delta_chi2_default_accuracy"])
    for x in comparisons)},indent=2,allow_nan=False)+"\n")

fig,ax=plt.subplots(figsize=(9.8,4.0))
labels=[x["training"].replace("CMB+BAO+corrected Pantheon+","Corrected Pantheon+").replace(
    "CMB+BAO","CMB + BAO only") for x in comparisons]
positions=np.arange(len(labels))
ax.axvline(0,color="#596775",linestyle="--",linewidth=1)
ax.scatter([x["delta_chi2"] for x in comparisons],positions-.17,color="#245a7a",label="Nonlinear prediction",s=46)
ax.scatter([x["delta_chi2_linear_model"] for x in comparisons],positions,color="#a54429",label="Linear matter power",s=39,marker="s")
ax.scatter([x["delta_chi2_after_binned_amplitude_profile"] for x in comparisons],
           positions+.17,color="#627a45",label="Binned amplitude diagnostic",s=42,marker="D")
ax.set_yticks(positions,labels)
ax.invert_yaxis()
ax.set_xlabel(r"Reconstructed lensing $\Delta\chi^2$ (ALP 17751 minus $\Lambda$CDM)")
ax.set_title("Reconstructed lensing scores at the frozen fits",loc="left",fontsize=14,fontweight="bold",pad=12)
ax.legend(loc="lower center",bbox_to_anchor=(.5,-.45),ncol=3,frameon=False)
ax.tick_params(axis="y",length=0)
ax.spines[["top","right","left"]].set_visible(False)
ax.set_xlim(left=-.035)
fig.subplots_adjust(left=.245,right=.96,top=.83,bottom=.29)
fig.savefig(a.plot,dpi=180,facecolor="white")
