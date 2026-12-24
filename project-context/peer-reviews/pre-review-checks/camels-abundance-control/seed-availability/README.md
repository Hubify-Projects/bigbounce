# Which public CAMELS boxes can repeat the response test?

The public first-generation IllustrisTNG and SIMBA 1P, CV and LH manifests contain one seed with the same five-amplitude sweep: **67**. The CV sets share **27 matched seeds** between the two models, all at the fiducial amplitude 0.8. Each LH set has 1,000 seed values for 1,000 cosmology/feedback designs. None supplies within-seed amplitude variation.

The CV pair can measure fluctuations in abundance and cross-model abundance differences at the same initial conditions. This cannot establish the sampling distribution of a finite-difference response. A controlled across-seed response test needs several matched-phase amplitude perturbations. A separate LH regression would estimate a conditional mean derivative under the chosen model and extrapolation checks.

Run `python3 manifest-audit.py` to obtain and compare all six official manifests over HTTPS. The exact byte digests, row counts and matching results are in [the manifest receipt](manifest-receipt.json). The matching key uses every numeric field except the varied amplitude and includes the initial-condition seed. Only the first-generation releases for these two models and three sets were checked.

[CAMELS parameter manifests](https://camels.readthedocs.io/en/latest/parameters.html) · [Simulation-set definitions](https://camels.readthedocs.io/en/latest/suites_sets.html)

## Fiducial abundance across all 27 matched seeds

For the corrected redshift-zero FoF/Subfind catalogs, counts used total bound stellar mass for centrals and satellites in the same 25 h⁻¹ Mpc periodic volume. All counts use the fiducial σ₈ = 0.8.

| Minimum stellar mass (M☉/h) | IllustrisTNG mean ± sample SD | SIMBA mean ± sample SD | Paired SIMBA − TNG mean ± sample SD | Sample covariance (count²) |
| --- | ---: | ---: | ---: | ---: |
| 10⁹ | 391.48 ± 18.09 | 532.52 ± 37.96 | 141.04 ± 27.69 | 500.82 |
| 10¹⁰ | 119.59 ± 9.77 | 134.11 ± 15.32 | 14.52 ± 9.94 | 115.62 |
| 10¹¹ | 7.00 ± 2.02 | 9.74 ± 1.83 | 2.74 ± 2.21 | 1.27 |

Every 10¹¹ box in both suites had fewer than 20 objects. The differences apply to these simulation models and stellar-mass cuts. Their standard deviations describe box-to-box changes at the fiducial amplitude. They cannot be used as uncertainty bars on the finite-step response curves.

The 54 archived field reads transferred 39,649,280 bytes of HTTP range payload in 473.77 seconds on the Pro. Each catalog identity is constrained by its URL, ETag, Last-Modified header, file size and SHA-256 digest of the decoded stellar-mass values. The initial three pairs matched exactly on the full run. The [protocol](cv-protocol.md) and [catalog receipt](cv-fiducial-receipt.json) record the selection and data. The existing [range-reader implementation](../simba/range_measure.py) defines how bounded catalog reads validate their HTTP ranges. Run `python3 cv-summary.py` to reproduce every aggregate from the archived counts without network or model calls.

![Matched IllustrisTNG and SIMBA galaxy counts at the two mass cuts where every box passed the count floor. Each point is one seed pair, and the diagonal marks equal counts.](cv-paired-scatter.png)

Run `python3 cv-paired-scatter.py` with Matplotlib to recreate the chart from the archived counts.
