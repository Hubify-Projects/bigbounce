"""Replay the released ACT DR6 EB+TB fits with residual leakage."""
from hashlib import file_digest
import json
from pathlib import Path
import time

import numpy as np
from scipy.stats import chi2
from act_dr6_analysis.binning import BandPowers
from act_dr6_analysis.mle import MLE

root = Path(__file__).resolve().parent
bands = ["pa4_f220", "pa5_f090", "pa5_f150", "pa6_f090", "pa6_f150"]
priors = {
    "same_array_rho_0.90": "diag0.09-0.09-0.11_PA90_pa456",
    "independent": "diag0.09-0.09-0.11_pa456",
    "same_frequency_rho_0.90": "diag0.09-0.09-0.11_nu90_pa456",
}
hashes = {}
for line in (root / "inputs.sha256").read_text().splitlines():
    expected, relative = line.split()
    source = root / relative
    with source.open("rb") as data:
        digest = file_digest(data, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"Input hash mismatch for {relative}")
    hashes[source.name] = digest
hashes = dict(sorted(hashes.items()))

fits = {}
for label, prior in priors.items():
    start = time.monotonic()
    estimator = MLE(
        bands, "abg", "EBxTB", BandPowers("baseline"),
        alpha_prior_file=prior, exclude_auto_spectra=False,
        include_off_diagonal_obs_blocks=True, ell_diagonal=False,
    )
    estimator.load_data()
    result = estimator.solve(save=False, verbose=False)
    beta = result["bands"].index("beta")
    fits[label] = {
        "beta_deg": float(np.rad2deg(result["angs/rad"][-1][beta])),
        "sigma_deg": float(np.rad2deg(result["sigma/rad"][-1][beta])),
        "iterations": len(result["angs/rad"]) - 1,
        "chi2": float(result["chi square"]),
        "dof": int(result["dof"]),
        "pte": float(chi2.sf(result["chi square"], result["dof"])),
        "elapsed_seconds": time.monotonic() - start,
    }
    print(label, fits[label], flush=True)
output = {
    "scope": "ACT DR6 EB+TB only, five bands, fitted residual intensity-to-polarization leakage.",
    "upstream_commit": (root / "act-only.sha").read_text().strip(),
    "data_sha256": hashes,
    "fits": fits,
}
(root / "act-only-result.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
