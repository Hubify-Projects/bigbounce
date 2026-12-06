"""Compare the two ALP stress integrations and render their diagnostic."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "refined", "histories", "summary", "figure"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with np.load(args.baseline) as a, np.load(args.refined) as b, np.load(args.histories) as h:
        for name in ("ids", "redshift", "k"):
            assert np.array_equal(a[name], b[name])
        assert np.array_equal(a["ids"], h["ids"])
        assert np.array_equal(a["redshift"][[0,2]], [1088.8, 7.7])
        assert np.isfinite(a["rho"]).all() and np.isfinite(b["rho"]).all()
        def delta(key):
            return float(np.max(abs(a[key]-b[key])))
        checks = {key: delta(key) for key in ("rho","pressure","max_rho","fraction","beta","field")}
        assert checks["max_rho"] < max(1e-9, 2e-3*np.max(b["max_rho"]))
        assert checks["rho"] < max(1e-9, 2e-3*np.max(abs(b["rho"])))
        k, z = b["k"], b["redshift"]
        curve = abs(b["rho"])
        envelope = b["max_rho"]
        per_k = np.max(envelope, axis=0)
        by_epoch = np.max(curve, axis=(0,1))
        pressure = np.max(abs(b["pressure"]), axis=(0,1))
        winner = np.unravel_index(np.argmax(envelope), envelope.shape)
        passes = b["max_bg"] < .01
        assert np.array_equal(passes, a["max_bg"] < .01)
        result = {
            "draws": len(b["ids"]),
            "wave_number_mpc_inverse": k.tolist(),
            "epochs_redshift": z.tolist(),
            "maximum_absolute_density_contrast_ratio_by_epoch": by_epoch.tolist(),
            "maximum_absolute_pressure_to_cdm_density_by_epoch": pressure.tolist(),
            "sampled_post_recombination_maximum_by_k": per_k.tolist(),
            "sampled_maximum_draw_id": int(b["ids"][winner[0]]),
            "largest_background_fraction": float(np.max(b["max_bg"])),
            "draw_ids_above_background_fraction_cap": b["ids"][~passes].astype(int).tolist(),
            "largest_density_ratio_in_draws_still_below_cap": float(np.max(envelope[passes])),
            "largest_recombination_angle_shift_deg_vs_previous_coupled_background":
                float(np.max(abs(b["beta"][:,0]-h["beta_rec_deg"]))),
            "maximum_absolute_replay_differences": checks,
        }
    args.summary.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    for i, epoch in enumerate(z):
        ax.loglog(k, np.max(curve[:,:,i], axis=0), ".-", label=f"z = {epoch:g}")
    ax.loglog(k, per_k, "k--", lw=1.2, label="Sampled envelope after recombination")
    ax.set(xlabel=r"Wavenumber $k$ [Mpc$^{-1}$]",
           ylabel=r"Maximum $|\delta\rho_{\rm ALP}/\delta\rho_{\rm CDM}|$",
           title="Linear ALP density response on a fixed CAMB metric")
    ax.grid(True, which="major", alpha=.2)
    ax.legend(frameon=False, fontsize=9)
    fig.savefig(args.figure, dpi=175)


if __name__ == "__main__":
    main()
