"""Plot separate ACT and Planck paired fit scores against ALP mass."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
for field in ("act_score", "planck_score", "output"):
    parser.add_argument(field, type=Path)
args = parser.parse_args()
act = json.loads(args.act_score.read_text())["records"]
planck = {p["draw_id"]: p["cases"][1]["evolving_minus_constant"]
          for p in json.loads(args.planck_score.read_text())["scores"]}
mass = np.array([row["log10_mass_eV"] for row in act])
canvas = "#f5f7fb"
figure, (left, right) = plt.subplots(1, 2, figsize=(9,4.2), layout="constrained",
                                    facecolor=canvas)
for ax in (left, right):
    ax.set_facecolor(canvas)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#a9b9cc", alpha=.4)
    ax.axhline(0, color="#5d6d82", linewidth=.8)
    ax.set_xlabel(r"$\log_{10}(m_a / \mathrm{eV})$")
for label, color, marker in (("same_array_rho_0.90", "#24658a", "o"),
                            ("independent", "#98653b", "x")):
    values = [1e5 * row["fits"][label+"_free_beta"]["evolving_minus_constant"] for row in act]
    left.scatter(mass, values, label={"same_array_rho_0.90":"Correlated within array",
                                      "independent":"Independent angles"}[label],
                 color=color, marker=marker, s=21, alpha=.85)
left.set_title("ACT DR6 acoustic polarization", loc="left", fontweight="bold")
left.set_ylabel(r"Paired score difference ($10^{-5}$ units)")
left.legend(frameon=False, loc="upper left", fontsize=8)
right.scatter(mass, [planck[row["draw_id"]] for row in act], color="#aa4b37", s=21)
right.set_title("Planck PR4 low-multipole polarization", loc="left", fontweight="bold")
right.set_ylabel("Paired score difference")
figure.suptitle("Evolving versus constant rotation on the same 58 histories",
                x=.008, ha="left", fontweight="bold", fontsize=13.5)
figure.savefig(args.output, dpi=190, facecolor=canvas)
