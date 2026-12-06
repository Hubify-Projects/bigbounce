# ALP likelihood close to the spectator energy cap

At the lowest-scoring mass of the prior scan, a refit just inside the 1% energy cap improved the paired score by 0.030 χ² for corrected Pantheon+ and 0.014 χ² for DES-Dovekie. Both improvements were below one χ² unit relative to flat ΛCDM. Both refits converged in two optimizer rounds.

| Supernova sample | Δχ² versus flat ΛCDM | Δχ² versus previous sampled angle | Certified upper peak energy fraction |
| --- | ---: | ---: | ---: |
| Corrected Pantheon+ | −0.87357 | −0.03038 | 0.99820% |
| DES-Dovekie | −0.78578 | −0.01401 | 0.99813% |

The nominal mass is 5.01187 × 10⁻³³ eV and the new angle is 0.15067998 rad. It is 100.25% of the reference-cosmology angle boundary and was chosen after examining the primary scan. Refitting the six cosmological parameters moves the physical energy fraction. At their recovered values, both models satisfy the original cap. Independent integration of the scalar equations on the matched standard background reproduced both sampled peak fractions within 5 × 10⁻¹⁶. Conservative peak bounds account for between-sample maxima under the original monotonicity assumptions.

The primary parity-even CMB and reconstruction scores still favor flat ΛCDM. Supernova distances provide most of the gain. The fits use the same CMB and BAO probes. The default numerical settings give the same sign for the small incremental gain, −0.02408 and −0.00910. These are likelihood comparisons for an exploratory local refinement. A global model conclusion needs a calibrated search and physical and data-model sensitivity tests.

[Primary family scan and baselines](https://github.com/Hubify-Projects/bigbounce/tree/4e6ed7d97b0668b718d10f3394e8ffc83ac39ef6/research/alp-joint-family-scan-20261206) · [Per-probe score changes](near-cap-results.json) · [Fixed-cosmology cap brackets](fixed-cosmology-cap.json) · [Refinement protocol](PROTOCOL.md)

Use the parent scan's pinned dependencies and four-decimal convergence criteria. Run `bash run-local.sh /absolute/path/to/refine-angle.py /absolute/path/to/refit-output` from the completed parent scan directory. The two matched flat ΛCDM and previous-angle fits in the parent archive supply the score comparisons. The numerical outputs are linked under `fits/`. All runs were on the Pro CPU.
