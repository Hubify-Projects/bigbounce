"""Sensitivity to tracer and redshift-dependent calibration in the pinned C15 surrogate."""
import argparse
import hashlib
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

def load_pinned_model(source):
    sys.path.insert(0, str(source / "scripts"))
    with redirect_stdout(sys.stderr):
        import c15_channel_native_fisher
    return c15_channel_native_fisher


def outer(left, middle, right):
    return np.einsum("a,b,c->abc", left, middle, right)


def derivatives_by_bin(model, index, window_response=False):
    c13 = model.c13
    n_tracers = c13.N_TR
    amplitude = c13.F_NL_BOUNCE
    redshift = c13.Z_C[index]
    volume = c13.bin_volume(*c13.ZEDGES[index], c13.F_SKY)
    k, widths, triangles = c13.triangle_set(
        2 * np.pi / volume ** (1 / 3), 0.2 * (1 + redshift), c13.N_KBIN
    )
    bias = c13.BIAS[:, index]
    density = c13.NDENS[:, index]
    matter = np.array([c13.P_m(ki, redshift) for ki in k])
    transfer = np.array([c13.M_kz(ki, redshift) for ki in k])
    damping = np.array([
        [c13.photoz_damp(ki, redshift, width) for ki in k] for width in c13.SIGZ_REL
    ])
    tracer_density = bias[:, None] * damping
    bias_response = 2 * c13.DELTA_C * (bias[:, None] - c13.P_UNIV) / transfer
    if window_response:
        bias_response *= damping
    whitener = [
        np.linalg.solve(np.linalg.cholesky(model.c13_pgg(bias, density, damping, matter, i)), np.eye(n_tracers))
        for i in range(len(k))
    ]
    result = np.zeros((2 + n_tracers, 2 + n_tracers))
    for i, j, m in triangles:
        scales = k[[i, j, m]]
        gravity = c13.B_matter_grav(*scales, redshift)
        window = outer(*tracer_density[:, [i, j, m]].T) * np.prod(transfer[[i, j, m]])
        primordial = window * c13.Bphi_bounce(*scales)
        projection = window * model.gr_reduced(*scales)
        density_a, density_b, density_c = tracer_density[:, [i, j, m]].T
        responses = []
        for tracer in range(n_tracers):
            column = np.eye(n_tracers)[tracer]
            responses.append(gravity * (
                outer(column * bias_response[tracer, i], density_b, density_c)
                + outer(density_a, column * bias_response[tracer, j], density_c)
                + outer(density_a, density_b, column * bias_response[tracer, m])
            ))
        signal = primordial + np.sum(responses, axis=0)
        tensor = np.stack([signal, projection, *[amplitude * response for response in responses]])
        whitened = np.einsum(
            "xa,yb,zc,pabc->pxyz", whitener[i], whitener[j], whitener[m], tensor,
            optimize=True
        ).reshape(len(tensor), -1)
        n_modes = volume**2 * np.prod(scales * widths[[i, j, m]]) / (8 * np.pi**4)
        result += (whitened @ whitened.T) * max(n_modes, 1e-30) / (c13.s_B(i,j,m) * volume)
    return result


def information_snr(fisher, amplitude):
    # Empty tracer/bin cells contribute exact null nuisance directions.
    active = np.diag(fisher)[1:] > 0
    q = fisher[1:, 0][active]
    nuisance = fisher[1:, 1:][np.ix_(active, active)]
    scale = np.sqrt(np.diag(nuisance))
    scaled_q = q / scale
    scaled_nuisance = nuisance / scale[:, None] / scale
    fit, *_ = np.linalg.lstsq(scaled_nuisance, scaled_q, rcond=1e-12)
    np.testing.assert_allclose(scaled_nuisance @ fit, scaled_q, rtol=1e-8, atol=1e-9)
    info = fisher[0, 0] - scaled_q @ fit
    assert info > 0
    return abs(amplitude) * np.sqrt(info)


def snr(fisher, correlation, width, amplitude):
    if width == 0:
        return information_snr(fisher[:2, :2], amplitude)
    reduced = fisher.copy()
    if np.isfinite(width):
        reduced[2:, 2:] += np.linalg.inv(correlation) / width**2
    return information_snr(reduced, amplitude)


def fixed_coherent_prior(fisher, zero_contrast_snr, amplitude):
    n = len(fisher) - 2
    common = np.full((n, n), 1 / n)
    contrast = np.eye(n) - common

    def q_snr(width):
        if width == 0:
            return zero_contrast_snr
        reduced = fisher.copy()
        # beta = mean * 1 + residual. width is the std. dev. in each
        # orthonormal residual direction, with the mean held to 30%.
        reduced[2:, 2:] += common / (n * 0.3**2) + contrast / width**2
        return information_snr(reduced, amplitude)

    free = q_snr(np.inf)
    return {
        "contrast_width_zero": q_snr(0),
        "curve": [{"width": float(w), "snr": q_snr(w)} for w in np.linspace(0, 1.5, 151)],
        "contrast_width_30pct": q_snr(0.3),
        "contrast_width_free": free,
        "two_sigma_max_contrast_width": brentq(lambda w: q_snr(w) - 2, 1e-4, 100)
        if free < 2 < zero_contrast_snr else None,
    }


def summarize(fisher, amplitude):
    n = len(fisher) - 2
    result = {}
    for rho in (0, 0.5, 0.99):
        correlation = (1 - rho) * np.eye(n) + rho * np.ones((n, n))
        fixed = snr(fisher, correlation, 0, amplitude)
        free = snr(fisher, correlation, np.inf, amplitude)
        result[str(rho)] = {
            "snr_fixed": fixed, "snr_free": free,
            "snr_at_30pct": snr(fisher, correlation, 0.3, amplitude),
            "two_sigma_width": brentq(lambda width: snr(fisher, correlation, width, amplitude) - 2, 0, 100),
            "three_sigma_width": brentq(lambda width: snr(fisher, correlation, width, amplitude) - 3, 0, 100),
        }
    return result


def active_calibration(fisher):
    selected = np.r_[True, True, np.diag(fisher)[2:] > 0]
    return fisher[np.ix_(selected, selected)]


def plot(result, output):
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12})
    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    fig.patch.set_facecolor("#f8f9fb")
    ax.set_facecolor("#f8f9fb")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#9ca3af")
    ax.set_title("How calibration freedom changes the bounce sensitivity", loc="left",
                 fontsize=15, weight="bold", pad=16)
    ax.text(0, 1.008, "Mean calibration held at 30% uncertainty", transform=ax.transAxes,
            color="#374151", fontsize=10, va="bottom")
    ax.set_xlabel("Prior width on relative calibration modes")
    ax.set_ylabel("Conditional Fisher sensitivity (σ)")
    ax.set(ylim=(1.8, 2.43), xlim=(0, 1.5))
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", color="#dce0e7", linewidth=0.8)
    ax.axhline(2, color="#4b5563", linestyle=":", linewidth=1.5)
    ax.text(0.02, 2.015, "2σ reference", color="#374151", fontsize=10)
    for key, label, color, style in (
        ("one_per_tracer", "5 tracer responses", "#1c6480", "--"),
        ("one_per_tracer_bin", "29 tracer–redshift responses", "#963f32", "-"),
    ):
        sample = result[key]["curve"]
        ax.plot([point["width"] for point in sample], [point["snr"] for point in sample],
                label=label, color=color, linestyle=style, linewidth=2.5)
        cutoff = result[key]["two_sigma_max_contrast_width"]
        ax.scatter([cutoff], [2], color=color, zorder=4, s=40)
    ax.legend(frameon=False, loc="lower left", fontsize=10)
    fig.savefig(output, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Root of extracted focused_paper_source_integration")
    parser.add_argument("--figure", type=Path, help="Optional output path for the companion PNG")
    args = parser.parse_args()
    source = args.source.resolve()
    model = load_pinned_model(source)
    c13 = model.c13
    n_tracers, n_bins = c13.N_TR, c13.N_ZBINS
    amplitude = c13.F_NL_BOUNCE

    per_bin = [derivatives_by_bin(model, index) for index in range(n_bins)]
    tracer = sum(per_bin)
    cell = np.zeros((2 + n_tracers * n_bins,) * 2)
    for index, block in enumerate(per_bin):
        ids = [0, 1, *range(2 + index * n_tracers, 2 + (index + 1) * n_tracers)]
        cell[np.ix_(ids, ids)] += block
    shared_map = np.zeros((len(tracer), 3))
    shared_map[0, 0] = shared_map[1, 1] = 1
    shared_map[2:, 2] = 1
    shared = shared_map.T @ tracer @ shared_map

    expected = np.array(model.total_joint_fisher("bounce")["F_3x3"])
    order = [0, 2, 1]
    expected = expected[np.ix_(order, order)]
    np.testing.assert_allclose(shared, expected, rtol=2e-11, atol=1e-12)
    tracer = active_calibration(tracer)
    cell = active_calibration(cell)
    results = {label: summarize(block, amplitude) for label, block in [
        ("one_common", shared), ("one_per_tracer", tracer), ("one_per_tracer_bin", cell),
    ]}
    zero_contrast_snr = results["one_common"]["0"]["snr_at_30pct"]
    matched_mean = {
        "one_per_tracer": fixed_coherent_prior(tracer, zero_contrast_snr, amplitude),
        "one_per_tracer_bin": fixed_coherent_prior(cell, zero_contrast_snr, amplitude),
    }
    if args.figure:
        plot(matched_mean, args.figure)
    frozen = source / "outputs/c15_channel_native_fisher.json"
    print(json.dumps({
        "pinned_source": "45a8b71b6e88b294e38403428518cd493491d373",
        "archived_artifact_sha256": hashlib.sha256(frozen.read_bytes()).hexdigest(),
        "held_fixed": ["Gaussian diagonal-triangle covariance", "survey grid", "background cosmology", "transmitted amplitude -35/16"],
        "marginalized": "one shared relativistic projection amplitude",
        "active_calibration_directions": {"common": 1, "per_tracer": len(tracer) - 2, "per_tracer_bin": len(cell) - 2},
        "common_3x3_max_relative_error": float(np.max(np.abs(shared / expected - 1))),
        "fingerprint": {"numpy": np.__version__, "camb": c13.camb.__version__, "python": sys.version.split()[0]},
        "independent_or_correlated_equal_marginal_width": results,
        "common_mean_30pct_stddev_plus_contrast_width": matched_mean,
    }, indent=2))


if __name__ == "__main__":
    main()
