"""Summarize complementary CMB evaluations without combining odd likelihoods."""
import argparse
import json
from pathlib import Path

import numpy as np


def load(root, filename):
    return json.loads((root/filename).read_text())


def indexed(rows):
    result = {row["draw_id"]:row for row in rows}
    assert len(result)==len(rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--figure",type=Path)
    args = parser.parse_args()
    f = args.root
    tr = indexed(load(f,"full/result.json")["records"])
    act = indexed(load(f,"act.json")["records"])
    pa = indexed(load(f,"planck.json")["scores"])
    ev = load(f,"even.json")
    even = indexed(ev["draws"])
    act_check = indexed(load(f,"act-precision.json")["records"])
    pa_check = indexed(load(f,"planck-precision.json")["scores"])
    a_refit = indexed(load(f,"act-refitted.json")["records"])
    p_refit = indexed(load(f,"planck-refitted.json")["scores"])
    assert a_refit.keys()==p_refit.keys() and a_refit.keys() <= act.keys()
    assert tr.keys()==act.keys()==pa.keys()==even.keys()
    assert pa_check.keys()==act_check.keys() and act_check.keys() <= act.keys()
    assert len(tr)==58
    ids = sorted(tr)

    def act_stat(row, mode):
        return row["fits"][mode]["evolving_minus_constant"]

    def pa_stat(row, i):
        return row["cases"][i]["evolving_minus_constant"]
    angular = [pa[ids[0]]["cases"][i]["angle_deg"] for i in range(3)]
    starts = {str(angle):[min(pa_stat(row,i) for row in pa.values()),
                          max(pa_stat(row,i) for row in pa.values())]
              for i,angle in enumerate(angular)}
    modes = list(act[ids[0]]["fits"])
    a_max = {mode:max(abs(act_stat(row,mode)) for row in act.values()) for mode in modes}
    a_precision = max(abs(act_stat(act[key],mode)-act_stat(row,mode))
                      for key,row in act_check.items() for mode in modes)
    p_precision = max(abs(pa_stat(pa[key],i)-pa_stat(row,i))
                      for key,row in pa_check.items() for i in range(3))
    a_worst = max(abs(act_stat(row,mode)) for row in act.values() for mode in modes)
    assert a_precision < .3*a_worst and p_precision < 1e-3
    source_delta = np.array([even[i]["zero"]["score"]-ev["lcdm_fixed"]["score"] for i in ids])
    rotation_delta = np.array([even[i]["evolving"]["score"]-even[i]["constant"]["score"] for i in ids])
    mass = [tr[i]["log10_mass_eV"] for i in ids]
    beta = [tr[i]["beta_at_fiducial_peak_deg"] for i in ids]
    output = {
        "draws":len(ids),
        "planck_coupled_evolving_minus_constant_by_angle":starts,
        "act_coupled_max_abs_evolving_minus_constant":a_max,
        "max_fitted_act_angle_change_deg":
            max(abs(pair["constant_beta_deg"]-pair["evolving_beta_deg"])
                for r in act.values() for pair in r["fits"].values()),
        "high_accuracy_draw_ids":sorted(act_check),
        "max_act_score_change_with_precision":a_precision,
        "max_planck_score_change_with_precision":p_precision,
        "matched_peak_angle_range_deg":[min(beta),max(beta)],
        "even_unrotated_coupled_minus_lcdm_at_fixed_cosmology_with_calibration_profile":
            [float(source_delta.min()),float(source_delta.max())],
        "even_evolving_minus_constant_with_calibration_profile":
            [float(rotation_delta.min()),float(rotation_delta.max())],
        "unrotated_h0_profiles":ev["unrotated_h0_profiles"],
        "odd_scores_at_profiled_h0": [
            {"draw_id":draw,
             "act_max_abs_evolving_minus_constant":max(abs(act_stat(a_refit[draw],mode)) for mode in modes),
             "planck_evolving_minus_constant_by_angle":[pa_stat(p_refit[draw],i) for i in range(3)]}
            for draw in sorted(a_refit)
        ],
    }
    (f/"summary.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    if args.figure:
        import matplotlib.pyplot as plt
        fig,axes = plt.subplots(1,3,figsize=(12,4),layout="constrained")
        axes[0].scatter(mass,source_delta,s=18,color="#28536b",label="Fixed H₀")
        profile = {r["draw_id"]:r for r in ev["unrotated_h0_profiles"]}
        for j,draw in enumerate(i for i in profile if i is not None):
            i = ids.index(draw)
            after = profile[draw]["h_profile"]["score"]-profile[None]["h_profile"]["score"]
            axes[0].plot([mass[i]]*2,[source_delta[i],after],lw=1,color="#8a5f16",alpha=.55)
            axes[0].scatter(mass[i],after,s=37,marker="D",color="#8a5f16",
                            label="Profile H₀ for two draws" if j==0 else None,zorder=3)
        axes[0].legend(frameon=False,loc="upper left",fontsize=8)
        axes[0].axhline(0,lw=.8,alpha=.5,color="black")
        axes[0].set(title="ACT + complementary Planck",ylabel="Coupled minus ΛCDM score")
        axes[1].scatter(mass,[pa_stat(pa[i],1) for i in ids],s=18,color="#a35126")
        axes[1].set(title="Planck low-ℓ polarization",ylabel="Evolving minus constant score")
        axes[2].scatter(mass,1e5*np.array([act_stat(act[i],modes[0]) for i in ids]),s=18,color="#416b48")
        axes[2].axhline(0,lw=.8,alpha=.5,color="black")
        axes[2].set(title="ACT EB + TB",ylabel="Evolving minus constant score × 100,000")
        for ax in axes:
            ax.set_xlabel(r"$\log_{10}(m_a/\mathrm{eV})$")
            ax.grid(alpha=.22)
        fig.savefig(args.figure,dpi=190)


if __name__ == "__main__":
    main()
