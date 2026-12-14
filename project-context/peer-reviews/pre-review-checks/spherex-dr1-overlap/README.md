# SPHEREx DR1 and DESI spectroscopic overlap pilot

At the published DESI DR1 example field of RA = 56°, Dec = −9°, the public Iron main/dark Redrock file gives 23 galaxy spectra inside 0.1° with ZWARN = 0. The three nearest such spectra, with redshifts 0.72679, 1.33341 and 1.00224, each have SPHEREx DR1 image footprints in all six detectors. IRSA SIA2 returned 242, 242 and 243 unique detector-image identifiers. These are archive footprint hits. Each detector spans a range of wavelengths, and these counts do not establish independent channels, usable photometry, or a successful redshift.

The first target's first detector-1 footprint also returns a 12×12-pixel FITS cutout (3,954,240 bytes). The image WCS places the requested target inside it. The nearest pixel has finite brightness and positive finite variance. Its only set flag is the known-source mask at bit 21, which calls for checking source contamination in the fitting aperture. The file includes variance, mask, ePSF and wavelength extensions. This pilot did not fit a flux or infer a SPHEREx redshift.

The three SIA HTML responses, the DESI catalog and the cutout total 6,657,479 payload bytes, excluding exploratory queries. The [overlap receipt](overlap-receipt.json) and the [cutout receipt](first-cutout-receipt.json) preserve source IDs, access URLs and content digests.

## Replay

1. Save the pinned [DESI Redrock FITS](https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/healpix/main/dark/230/23040/redrock-main-dark-23040.fits) as `desi-redrock-23040.fits` in this directory and compare its SHA-256 to the overlap receipt.
2. Run `python3 pilot.py` with Astropy and NumPy in an isolated copy. Confirm the DESI TARGETIDs and detector-image counts. IRSA can change its metadata responses as the archive is updated.
3. Append `?center=55.97391707935291,-8.980595831413059&size=0.02` to the exposure URL in the cutout receipt. Compare the returned FITS digest, image shape and celestial WCS position.
4. For a redshift calibration extension, preregister an optically selected sample matched in redshift, magnitude, field depth and galaxy type. Extract SPHEREx forced spectra with the survey ePSF and masks. Compare the fitted redshifts and outlier rates against the held-back DESI spectra. The full bispectrum covariance requires separate survey-volume mocks and an estimator.

Sources: [DESI DR1 file access](https://data.desi.lbl.gov/doc/access/) · [SPHEREx DR1 spectral images](https://doi.org/10.26131/IRSA678) · [IRSA SIA2 and cutouts](https://irsa.ipac.caltech.edu/spherex-archive-documentation/spherex-data-access/) · [Photometry and mask definitions](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html).

## Single-exposure point-template diagnostic

Using the archived cutout, the planar-background fit at the fixed DESI position gives a point-template coefficient of 0.10383 ± 0.03926 in summed native-pixel surface-brightness units. The quoted uncertainty assumes diagonal pixel noise. The residual χ² is 184.60 for 137 degrees of freedom. The constant-background estimate is 0.10608, and the four fixed ±0.25-pixel perturbations span 0.07861–0.12028.

The cutout contains 98 unflagged pixels, 43 with only the SOURCE bit and 3 with only the OUTLIER bit. The fit inspects all 144 pixels and excludes the three outliers. Excluding all SOURCE-flagged pixels removes 43 additional pixels. The diagonal uncertainty increases from 0.03926 to 7.03461. The retained weight information for the coefficient is only 0.0031% of the original, even though the fit remains full rank. This tests mask sensitivity rather than identifying which source contributed the modeled light.

The 2,000 fixed-seed synthetic injections gave a bias of 0.0086 nominal standard deviations and 69.85% empirical one-sigma coverage. Injecting into the actual cutout recovered the applied increment to numerical precision. These checks validate the linear fit under the assumed noise. They supply no calibrated detection, deblending, integrated flux, or redshift.

![The observed cutout after plane removal, fitted point template, and residual at a fixed public DESI coordinate. The same diagonal noise scale is used in all three panels.](epsf-diagnostic.png)

Run `python3 epsf-fit.py --figure` with Astropy, NumPy, SciPy and Matplotlib after retrieving the exact FITS as `first-cutout.fits`. The [fixed protocol](epsf-test-protocol.md), [fit receipt](epsf-fit-receipt.json), and [IRSA ePSF guide](https://caltech-ipac.github.io/irsa-tutorials/spherex-psf/) record the assumptions. The [next pilot design](photoz-pilot.md) defines a held-back test on public data.

## Repeat-exposure follow-up

The [wavelength-matched repeat screen](repeat/README.md) compares six fixed pairs after evaluating the local WCS at each galaxy. All six differences were within 1.61 diagonal-noise errors. The three galaxies share the same four exposures, which makes this a single-field engineering check.

### Pixel-mask audit

An offline replay checked the FITS SHA-256, the full cutout and a 2.5-pixel
aperture about the recorded target position for each of the 13 distinct
cutouts used by the first fit and the metadata-selected repeat fits. The
radius follows the [IRSA diagnostic aperture](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/SPHEREx_Expsupp.pdf#page=45).
The measurement itself fits the full cutout after excluding pixels with
non-SOURCE flags or invalid image or variance values.

The first aperture had 19 SOURCE-only pixels. Three OUTLIER pixels elsewhere
in that cutout were excluded by the fit. Across all 13 files, three apertures
contained nine distinct non-SOURCE-flagged pixels out of 257 sampled pixels.
The overlapping flag counts were eight HALO, two TRANSIENT and one OUTLIER.
The full cutouts had 75 non-SOURCE-flagged pixels out of 1,872. All 13 eligible
pixel counts match the original fit receipts. Flag names match the
FITS headers and the [IRSA flag reference](https://caltech-ipac.github.io/irsa-tutorials/spherex-intro/).

The check verifies flag handling in this field. Calibrated flux, galaxy
redshift and cross-exposure uncertainty still require separate validation.
Reacquire the pinned FITS files using the first-fit and repeat instructions
above, then run `python audit_flags.py` and compare the output with
[`flag-audit-receipt.json`](flag-audit-receipt.json).

![Four cutout pixel maps show the original aperture with no exclusion flags and
the three affected apertures with four, one and four excluded pixels.](flag-audit.png)

The circle marks the diagnostic aperture, and the cross marks the target
position. Counts use pixel centers. Run `python plot_flag_audit.py` with
Astropy, NumPy and Matplotlib after reacquiring the same cutouts to regenerate
the figure.

### Official extraction cross-check

IRSA's own Tractor path returned 15 Band 1 flux measurements for a single
development target. It recovered all four predetermined exposures. One pair
passed the nominal flag screen and differed by 0.147 diagonal errors. The
other pair contains a flagged transient and halo. The [official extraction
replay](official-spectrophotometry/README.md) includes the spectral table,
absolute units, exact archive join and scope of the result.

### Fresh-field extraction

The [fresh-field pilot](fresh-field/README.md) freezes two new development
fields and one sealed field before retrieving DESI redshift values. It records
72 targets with footprint coverage in every detector and two official
multi-object extraction submissions covering four development targets.
