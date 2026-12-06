"""Validate registered profile coverage and report the finite sampled surface."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

PROBES = ("CMB", "BAO", "SN", "lensing")


def joint_score(fit, resolution):
    return sum(fit["evaluations"][resolution][name] for name in PROBES)


def checked(directory, tag, fingerprint=None, alternate=False):
    doc = json.loads((directory / f"{tag}.json").read_text())
    if doc["id"] != tag or doc["alternate_start"] != alternate:
        raise ValueError(f"Unexpected run identity {tag}")
    if fingerprint is not None and doc["fingerprint"] != fingerprint:
        raise ValueError("Input hashes differ between profiles")
    return doc


def extract(doc, null):
    fit = doc["result"]["fits"]["with_lensing"]
    last = fit["trace"][-1]
    certified = fit["energy_peak"]["upper"] < .01
    stable = (fit["converged"] and last["largest_step"] < .8*last["radius"]
              and last["spectator_cap_passed"])
    return {"delta_high":joint_score(fit, -1)-joint_score(null, -1),
            "delta_default":joint_score(fit, 0)-joint_score(null, 0),
            "energy_peak":fit["energy_peak"], "eligible":stable and certified,
            "delta_by_probe":{name:fit["evaluations"][-1][name]-null["evaluations"][-1][name]
                              for name in PROBES}}


def summarize(args):
    grid = json.loads(Path("grid.json").read_text())
    archive = json.loads(args.archive.read_text())
    controls = {(row["survey"], row["draw_id"]):row["fits"]["with_lensing"]
                for row in archive["results"]}
    surveys = [row["survey"] for row in archive["results"] if row["draw_id"] is None]
    rows = []
    fingerprint = checked(Path("profiles"), "survey0-lcdm")["fingerprint"]
    for i, survey in enumerate(surveys):
        control = checked(Path("profiles"), f"survey{i}-lcdm", fingerprint)
        selected = checked(Path("profiles"), f"survey{i}-17751", fingerprint)
        null = control["result"]["fits"]["with_lensing"]
        profile = extract(selected, null)
        expected = joint_score(controls[survey,17751], -1)-joint_score(controls[survey,None], -1)
        if not extract(control, null)["eligible"] or not profile["eligible"] or abs(profile["delta_high"]-expected) > .06:
            raise ValueError(f"Archived matched numerical control failed for {survey}")
        points = []
        for j, grid_row in enumerate(grid):
            for k, point in enumerate(grid_row["points"]):
                tag = f"survey{i}-m{j}-a{k}"
                result = checked(Path("profiles"), tag, fingerprint)
                expected_mass = 10. ** grid_row["log10_mass_eV"]
                if (result["mass_eV"] != expected_mass or result["angle_rad"] != point["angle_rad"]
                    or result["result"]["survey"] != survey):
                    raise ValueError(f"Registered coordinate mismatch in {tag}")
                points.append({"tag":tag, "log10_mass_eV":grid_row["log10_mass_eV"],
                               **point, **extract(result, null)})
        best = min((point for point in points if point["eligible"]), key=lambda p:p["delta_high"])
        row = {"survey":survey, "selected_draw":profile, "archived_selected_delta":expected,
               "points":points, "best_sampled":best}
        if args.require_alternate:
            alt = extract(checked(Path("alternate"), best["tag"], fingerprint, alternate=True), null)
            if (not alt["eligible"] or abs(alt["delta_high"]-best["delta_high"]) > .06
                or max(abs(p["delta_high"]-p["delta_default"]) for p in (best,alt)) > .08):
                raise ValueError(f"Best sampled point failed the preregistered stability gates for {survey}")
            row["alternate_start"] = alt
        rows.append(row)
    return rows


def plot(rows, path):
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.5), sharey=True, layout="constrained")
    points = [point for row in rows for point in row["points"] if point["eligible"]]
    limit = max(.15, max(abs(point["delta_high"]) for point in points))
    norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
    for ax, row in zip(axes, rows, strict=True):
        points = row["points"]
        stable = [point for point in points if point["eligible"]]
        unresolved = [point for point in points if not point["eligible"]]
        dots = ax.scatter([p["log10_mass_eV"] for p in stable], [p["angle_rad"] for p in stable],
                          c=[p["delta_high"] for p in stable], cmap="RdBu_r", norm=norm,
                          s=66, edgecolors="#49525b", linewidths=.6)
        if unresolved:
            ax.scatter([p["log10_mass_eV"] for p in unresolved], [p["angle_rad"] for p in unresolved],
                       marker="x", c="#474a4c", s=52, label="Unresolved")
        best = row["best_sampled"]
        ax.scatter(best["log10_mass_eV"], best["angle_rad"], s=170,
                   facecolors="none", edgecolors="#121720", linewidths=1.15, label="Lowest sampled score")
        ax.legend(loc="upper right", fontsize=8, frameon=False)
        ax.set_title("Corrected Pantheon+" if row["survey"]=="Pantheon+" else row["survey"], loc="left")
        ax.set_yscale("log")
        ax.set_xlabel(r"$\log_{10}(m/\mathrm{eV})$")
        ax.spines[["top","right"]].set_visible(False)
    axes[0].set_ylabel("Initial angle (radians)")
    fig.colorbar(dots, ax=axes, shrink=.83, label=r"Joint $\Delta\chi^2$ vs flat $\Lambda$CDM")
    fig.suptitle("Joint-likelihood scores across the sampled ALP family", fontsize=13, fontweight="bold")
    fig.savefig(path, dpi=175, facecolor="white")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--figure", type=Path)
    parser.add_argument("--require-alternate", action="store_true")
    args = parser.parse_args()
    rows = summarize(args)
    args.output.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    if args.figure:
        plot(rows, args.figure)
    for row in rows:
        best = row["best_sampled"]
        print(row["survey"], len(row["points"]), best["tag"], best["delta_high"])
