"""Quantify how the archived C15 nuisance response affects P2 sensitivity."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

AMPLITUDE = 35 / 16


def precision(width):
    return 1 / width**2


def information(block, width):
    a, b, c = block[0, 0], block[0, 1], block[1, 1]
    return a - b**2 / (c + precision(width))


def widest_prior(block, significance):
    a, b, c = block[0, 0], block[0, 1], block[1, 1]
    gap = a - (significance / AMPLITUDE)**2
    if gap <= 0:
        raise ValueError("Target is at or above the limit with bias fixed")
    required = b**2 / gap - c
    if required <= 0:
        raise ValueError("Target reached without a prior")
    return 1 / math.sqrt(required)


def summarize(fisher):
    fixed = fisher[:2, :2]
    free = fixed - np.outer(fisher[:2, 2], fisher[:2, 2]) / fisher[2, 2]
    scenarios = {"projection_free": free, "projection_fixed": fixed}
    checks = []
    result = {}
    for label, block in scenarios.items():
        matrix = fisher if label == "projection_free" else fixed
        targets = {}
        for significance in (2, 3):
            width = widest_prior(block, significance)
            updated = matrix.copy()
            updated[1, 1] += precision(width)
            direct = AMPLITUDE / math.sqrt(np.linalg.inv(updated)[0, 0])
            checks.append(abs(direct - significance))
            targets[str(significance)] = width

        result[label] = {
            "widest_fractional_bias_prior_width": targets,
            "significance_with_bias_free": AMPLITUDE * math.sqrt(information(block, math.inf)),
            "significance_at_30pct_prior": AMPLITUDE * math.sqrt(information(block, .3)),
            "significance_with_bias_fixed": AMPLITUDE * math.sqrt(block[0, 0]),
            "information_fraction_with_bias_free": information(block, math.inf) / block[0, 0],
        }
    result["max_target_verification_error"] = max(checks)
    return result, scenarios


def plot(scenarios, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.7), layout="constrained")
    widths = np.geomspace(.01, 1., 241)
    styles = {
        "projection_free": ("Projection amplitude marginalized", "#175381", "-"),
        "projection_fixed": ("Projection amplitude fixed", "#9c435f", "--"),
    }
    for key, block in scenarios.items():
        label, color, line = styles[key]
        ax.semilogx(100 * widths, AMPLITUDE * np.sqrt(information(block, widths)),
                    color=color, linestyle=line, linewidth=2.4, label=label)
        for target in (2, 3):
            ax.scatter(100 * widest_prior(block, target), target, s=34,
                       color=color, edgecolor="white", zorder=4)
    for level in (2, 3):
        ax.axhline(level, color="#8995a2", linewidth=.8, linestyle=":", zorder=0)
    ax.set(title="Bias calibration in the archived P2 surrogate",
           xlabel="Shared fractional bias prior width (%)",
           ylabel="Conditional sensitivity (σ)", xlim=(1, 100), ylim=(0, 3.7))
    ax.set_xticks([1, 3, 10, 30, 100], ["1", "3", "10", "30", "100"])
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower left")
    fig.savefig(destination, dpi=160)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--plot", type=Path)
    args = parser.parse_args()
    raw = args.archive.read_bytes()
    entry = json.loads(raw)["channel_native_results"]["bounce_template_3x3"]
    fisher = np.asarray(entry["F_3x3"], dtype=float)
    if fisher.shape != (3, 3) or not np.array_equal(fisher, fisher.T):
        raise ValueError("Expected the symmetric C15 3×3 Fisher matrix")
    result, scenarios = summarize(fisher)
    if args.plot:
        plot(scenarios, args.plot)
    print(json.dumps({"input_sha256": hashlib.sha256(raw).hexdigest(), **result}, indent=2))
