# Wavelength-matched SPHEREx repeat-exposure screen

We first froze a simple selection of five detector-1 exposures for each of three public DESI development galaxies. All 15 cutouts fit the point template and background plane. After reading the local wavelength and bandwidth at each actual sky position, only one pair met the preregistered interval-overlap and visit-separation criteria. Its standardized difference was 1.789. The wavelength screen explains why a common detector label alone is insufficient for repeat comparisons.

We then searched all 38 unique candidate exposures at all 114 target positions without downloading the image data. Stable HTTP range reads retrieved 12,024,000 payload bytes in 23.03 seconds on the Pro. The 38 full exposure files total 2,482,418,880 bytes, a 99.52% payload reduction for this metadata step. The screen found 8, 7 and 13 disjoint pairs within the three individual targets. We selected the two most closely matched disjoint pairs for each target before fitting.

The 12 resulting fits had local wavelength-interval overlaps of at least 99.7% and exposure separations of at least 9.64 days. Their six signed differences, divided by quadrature-combined diagonal-noise uncertainty, ranged from −0.164 to +1.607. All three galaxies used the same four parent exposures, so the six comparisons represent only two exposure pairs across a single sky field. This is a repeatability check on an approximate, fixed-position point-template estimator. Independent noise, morphology, deblending, calibration and photo-z accuracy remain open.

The initial 15 cutouts used 59,313,600 payload bytes in 33.51 seconds. For the matched fits, three of those files were reused. The other nine cutouts used 35,588,160 bytes. The matched fetch and fit took 18.90 seconds. These are measured transfer payloads and wall times rather than cost projections.

![The six matched brightness-sum differences in units of their diagonal-noise errors. Bars show one nominal propagated error.](repeat-pairs.png)

## Reproduce

Run these commands from this directory with Python 3.12+, Astropy, NumPy, SciPy and Matplotlib. The candidate manifest records the exact original detector-1 entries. Source URLs, cutout hashes and stable parent-object metadata are in the receipts. Use an isolated copy for a fresh replay with its parent overlap receipt.

1. `python3 acquire.py` downloads the 15 fixed reconnaissance cutouts from IRSA.
2. `python3 measure.py` fits each input and measures its local wavelength interval.
3. `python3 metadata_catalog.py` identifies matched pairs using only parent-image WCS range reads.
4. `python3 paired_evidence.py` reuses the reconnaissance cutouts it can, retrieves the remaining selected cutouts and verifies that each cutout reproduces the frozen parent-image WCS result. Use `--replay` after acquisition to recompute the six paired results with zero additional network reads.
5. `python3 plot_pairs.py` renders the archived comparisons.

[Initial protocol](protocol.md) · [Metadata selection protocol](metadata-protocol.md) · [Metadata receipt](metadata-catalog-receipt.json) · [Matched-fit receipt](paired-fit-receipt.json) · [IRSA spectral WCS conventions](https://caltech-ipac.github.io/irsa-tutorials/spherex-intro/#b-spectral-wcs).
