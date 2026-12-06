"""Map each lensed EB/TB history/control pair to the released ACT bins."""
import argparse
import json
from pathlib import Path

import numpy as np
from act_dr6_analysis.binning import BandPowers, bin_cls

parser = argparse.ArgumentParser(description=__doc__)
for name in ("spectra", "transfer_result", "output"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
result = json.loads(args.transfer_result.read_text())
rows = result["records"]
bins = BandPowers("baseline")
assert bins.g_b[-1] == 7525.5
required = max(max(group) for group in bins.g_info[2])
with np.load(args.spectra) as source:
    ell, ids = source["ell"], source["ids"]
    if not np.array_equal(ell, np.arange(len(ell))) or ell[-1] < required:
        raise ValueError(f"ACT bins require an unbroken grid through ell={required}")
    if ids.tolist() != [r["draw_id"] for r in rows]:
        raise ValueError("Transfer summary and spectrum identifiers differ")
    # Array order is draw, lensed constant/evolving, multipole, CAMBER spectrum.
    sampled = source["spectra"][:,:2,:,:]
    beta_peak = np.deg2rad([r["beta_at_fiducial_peak_deg"] for r in rows])
    constant = sampled[:, 0, :, :]
    if not np.allclose(constant[:, :, 4], .5*(constant[:, :, 1]-constant[:, :, 2])
                       * np.tan(4*beta_peak[:, None]), rtol=1e-9, atol=1e-11):
        raise ValueError("Constant EB fails the uniform rotation identity")
    if not np.allclose(constant[:, :, 5], constant[:, :, 3]*np.tan(2*beta_peak[:, None]),
                       rtol=1e-9, atol=1e-11):
        raise ValueError("Constant TB fails the uniform rotation identity")
    spectra = np.array([[[bin_cls(pair[:, col], bins.g_info) for col in (4, 5)]
                        for pair in draw] for draw in sampled])
    if not np.isfinite(spectra).all():
        raise ValueError("Nonfinite spectrum in an ACT bin")
    np.savez_compressed(args.output, ids=ids, bin_centers=bins.g_b, max_input_ell=ell[-1],
                        beta_peak_rad=beta_peak,
                        log_mass=[r["log10_mass_eV"] for r in rows], spectra_dl=spectra)
