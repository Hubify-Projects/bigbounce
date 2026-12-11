# CAMELS abundance-response control for Paper 2

The local PNG bias response (b_\phi) in the Paper 2 forecast matters because changes in galaxy selection affect abundance. A bounded control on corrected CAMELS FoF/Subfind catalogs checks how the response varies with finite-difference step and galaxy-formation model. It is a fixed-seed simulation result at redshift zero.

Both sets use the five tabulated (\sigma_8) values 0.6, 0.7, 0.8, 0.9 and 1.0, seed 67 and a (25\,h^{-1}\) Mpc box. Within each model, every other tabulated parameter is held fixed. We count all subhalos, including centrals and satellites, above the stated total bound stellar mass (M_{\star}\). For a fixed-volume pair, (b_\phi = 2\log(N_+/N_-)/\log(\sigma_{8,+}/\sigma_{8,-})\). Compare the 0.7/0.9 and 0.6/1.0 secants only when every endpoint contains at least 20 selected objects. The midpoint checks monotonicity. [IllustrisTNG parameters](https://users.flatironinstitute.org/~camels/Parameters/IllustrisTNG/CosmoAstroSeed_IllustrisTNG_L25n256_1P.txt) · [SIMBA parameters](https://users.flatironinstitute.org/~camels/Parameters/SIMBA/CosmoAstroSeed_SIMBA_L25n256_1P.txt)

| Simulation | Minimum (M_\star) ((M_\odot/h)) | Counts by increasing (\sigma_8) | Narrow (b_\phi) | Wide (b_\phi) |
| --- | ---: | --- | ---: | ---: |
| IllustrisTNG | (10^9) | 349, 395, 438, 432, 485 | 0.713 | 1.288 |
| SIMBA | (10^9) | 525, 574, 604, 636, 665 | 0.816 | 0.926 |
| IllustrisTNG | (10^{10}) | 79, 111, 134, 140, 165 | 1.847 | 2.884 |
| SIMBA | (10^{10}) | 120, 149, 165, 168, 176 | 0.955 | 1.500 |
| IllustrisTNG | (10^{11}) | 1, 2, 3, 4, 7 | Below count gate | Below count gate |
| SIMBA | (10^{11}) | 3, 6, 10, 11, 13 | Below count gate | Below count gate |

![Abundance curves and narrow-to-wide response shifts by galaxy-formation model and stellar-mass selection.](step-sensitivity.png)

On the right, each vertical segment connects the two finite steps for the same model and mass cut.

In the (10^{10},M_\odot/h) selection, the responses differ by 0.892 at the narrow step and 1.384 at the wide step. At (10^9\,M_\odot/h), the IllustrisTNG count drops from 438 to 432 between (\sigma_8=0.8) and 0.9. SIMBA is monotonic in these selections. These observations show step and model dependence within this control. A survey-specific calibration still needs independent seeds, a selection matched to the observables, and a covariance estimate. The present experiment supplies neither a continuum derivative nor an empirical covariance for Paper 2.

## Replay

Use Python 3.12, NumPy and h5py. Matplotlib is used for the optional plot. Work in an isolated copy so a fresh run can write acquisition logs without changing the retained evidence. The binary catalogs are acquired from the provider.

1. Run `python illustristng/acquire.py`, then `python illustristng/expand.py`. The initial pair and three extra catalogs used approximately 86.9 MB of catalog payload. Compare the fresh file SHA-256 values with the retained receipts and the counts with the retained step-sensitivity JSON. [Initial acquisition receipt](illustristng/acquisition.json) · [Expansion receipt](illustristng/expansion-acquisition.json) · [Step-sensitivity receipt](illustristng/step-sensitivity.json)
2. Save the [SIMBA parameter manifest](https://users.flatironinstitute.org/~camels/Parameters/SIMBA/CosmoAstroSeed_SIMBA_L25n256_1P.txt) as `simba/parameters.txt`. Run `python simba/range_measure.py`. The reader validates HTTP byte ranges and catalog identity and extracts the header and stellar-mass column. The measured run used 3.65 MB of HTTP payload including earlier metadata probes. Compare stable ETags, extracted column SHA-256 values and counts with the [SIMBA receipt](simba/range-result.json).
3. Run `python plot.py` to regenerate the chart. The fixed selections and step tests are recorded in the [initial protocol](illustristng/preregistration.md), [amplitude expansion](illustristng/expansion-preregistration.md) and [SIMBA protocol](simba/preregistration.md).
