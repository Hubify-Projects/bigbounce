# Neighbor leakage in an archived SPHEREx point-source fit

The [fixed injection protocol](protocol.md) asked whether a 10-error
neighbor can stay below a 0.25-error bias on the target. The replay used 13
pinned DR1 cutouts from five distinct detector-1 exposures in one development
field. Both background models were well conditioned on every nominal mask.
Direct injections agreed with the linear prediction to within
3.2 × 10⁻¹⁵ in transfer fraction.

| Tested offset | Constant background passed | Plane background passed | Largest bias across both, in nominal fit errors |
| ---: | ---: | ---: | ---: |
| 1.5 pixels | 2 / 104 | 2 / 104 | 1.832 |
| 2.0 pixels | 104 / 104 | 104 / 104 | 0.231 |
| 2.5 pixels | 104 / 104 | 104 / 104 | 0.221 |
| 3.0 pixels | 92 / 104 | 93 / 104 | 0.309 |

At three pixels the worst transfer is negative. A displaced positive
neighbor can lower the fitted target flux after local background removal.
Passing two tested radii gives no monotone clearance rule. Multiple
neighbors, extended profiles and other detectors are outside this test.

![Worst contamination bias across 13 archived cutouts for constant and planar backgrounds. Both curves fall below the 0.25-error tolerance at 2 and 2.5 pixels and rise above it at 3 pixels.](neighbor-response.png)

Run `python measure_leakage.py ARCHIVE_DIRECTORY > response.json` with
Astropy, NumPy and SciPy. Reacquire the hash-pinned first image and 12 matched
cutouts as described by the [original archive pilot](../README.md) and
[repeat cutout replay](../repeat/README.md). The [response receipt](response.json)
retains the signed result and stamp coverage for each tested direction.
Run `python plot_response.py` with Matplotlib to rebuild the figure.

The tested model uses a single point-source template, local diagonal
weights, and one fixed ePSF zone. Do not translate this detector-1 envelope
into a catalog cut for all six detectors. For the four-galaxy control,
evaluate the transfer using the actual exposure's PSF and masks at both
positions. Use broadband neighbor flux to rank positions and compare the
predicted ranking with measured blank flux before using it in a held-out
redshift test. No archival jobs, new pixel downloads, or held-out labels
were needed for this replay.
