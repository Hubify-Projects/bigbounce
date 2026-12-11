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
