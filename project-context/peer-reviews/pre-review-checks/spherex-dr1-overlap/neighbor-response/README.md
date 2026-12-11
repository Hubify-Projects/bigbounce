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

## Six-detector extension

The [preregistered extension](detector-protocol.md) froze one mid-band DR1
exposure per detector for the first bright development galaxy. The six
cutouts belong to four distinct pointings. Coordinate and detector-header
checks passed. The six public downloads totaled 23,800,320 bytes in 9.75
seconds on the Pro. The analysis used local CPU only.

| Tested offset | Constant background passed | Plane background passed |
| ---: | ---: | ---: |
| 2.0 pixels | 28 / 48 | 28 / 48 |
| 2.5 pixels | 48 / 48 | 48 / 48 |
| 3.0 pixels | 42 / 48 | 41 / 48 |

At 2 pixels detector 5 failed all eight directions with either background.
Its largest planar bias was 0.514 nominal fit errors. At 3 pixels the losses
were concentrated in detector 5, with some also in detectors 1 and 6.
Only 2.5 pixels passed every sampled case across the two backgrounds in
this extension. The detector-1 result at 2 pixels fails to transfer to the
other detectors. The position-level contamination check remains open.

![Directional pass counts out of eight per detector and offset. Both backgrounds passed every test at 2.5 pixels. Detector 5 passed no directions at 2 pixels.](six-detector-response.png)

The [frozen list](detector-plan.json) pins the six selected publisher
identifiers. The [download manifest](detector-downloads.json) gives URLs and
hashes. The [response receipt](detector-response.json) includes each signed
transfer and the direct-injection agreement. Use `python detector_pilot.py
fetch DIRECTORY` to reacquire the exact six files into an empty directory
and `python detector_pilot.py score DIRECTORY` to replay their measurements.
The 24-target validation field stays sealed.
