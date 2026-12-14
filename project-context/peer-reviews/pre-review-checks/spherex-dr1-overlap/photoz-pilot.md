# SPHEREx DR1 redshift calibration pilot design

Test whether adding calibrated SPHEREx forced spectra to a frozen optical-only fit improves redshift performance against held-back public DESI spectroscopy. This is a proposed public-data experiment independent of the private DESI matched-mock investigation. It tests photometric-redshift assumptions, one input to a survey-specific forecast. It supplies neither galaxy bias response nor bispectrum covariance.

## Freeze before reading test labels

1. Use only consistently processed SPHEREx DR1 images and DESI DR1 primary galaxy spectra with ZWARN = 0. Select three disjoint DESI tiles in the SPHEREx wide survey with overlap both in optical bands and across all six SPHEREx detectors. Hold one whole tile out. Keep duplicate TARGETIDs together and remove train/test duplicates. Publish selection coordinates, target IDs, quality rules and pipeline version before scoring.
2. Select a fixed brightness-limited sample from the overlap without looking at redshift error or whether a fit agrees. Use at least 24 eligible targets on the held-out tile for an extraction feasibility round. Treat an empty bin or insufficient usable measurements as a recorded result. The three initial archival targets remain development examples.
3. Fit the same optical model, flux inputs, priors, and likelihood grid for both methods. The second method adds DR1 forced spectra from the official ePSF/Tractor path. Freeze blending, known-source masks and variance handling before unblinding. Run blank-position and shuffled-coordinate controls, and retain duplicate-exposure residuals. Measure fit availability separately so one method cannot improve by silently dropping difficult targets.

## Scoring and stop condition

Score paired changes on the common test sample in median bias and normalized median absolute deviation of `(z_phot − z_spec)/(1+z_spec)`, catastrophic outlier fraction above 0.15, and one credible-interval coverage statistic. Publish the paired differences and label the first-tile results as feasibility. Require a second held-out field for an inference about transfer and uncertainty. If the blank-position extraction, repeat-exposure consistency or fit availability check fails, resolve that before interpreting the photo-z scores.

### What the first held-out field can resolve

Even with 24 successful fits and zero catastrophic outliers, the exact
one-sided 95% binomial upper bound is 11.7% under independent, common-rate
trials. The bound is calculated as `1 - 0.05**(1/n)`. At least 59 independent
successful fits with zero outliers are required to put this bound below 5%.
These are best-case illustrations. They do not size the paired comparison:
that depends on the two methods' discordant failures and their field-level
correlation. Record both missing fits and pair discordance. Add independent
fields if the eventual claim concerns survey-wide performance. Preserve the
24-target tile as a feasibility cohort.

The [four-target extraction pilot](fresh-field/README.md) confirms access
to usable DR1 wide measurements in both development fields after excluding
QR3. It also shows strong target-to-target mask yield variation. Before
unblinding, group repeated wavelengths and test uncertainty against
repeat-exposure differences, rather than treating every accepted exposure
row as an independent spectral channel.

## Data and resources

The first real cutout was 3,954,240 bytes. With 242 such cutouts per target, a naïve full fetch would transfer about 0.96 GB per target, or 23 GB for 24 targets, before ancillary files. Actual cutout sizes and exposure counts vary. Measure bytes and elapsed time on three development targets with reusable ePSF assets and archive-local access before scaling. The confirmed one-exposure diagnostic ran on the Pro without a GPU. GPU credits have no demonstrated role in this pilot.

[Official standalone SPHEREx spectrophotometry](https://caltech-ipac.github.io/irsa-tutorials/spherex-spectrophotometry-tool/) · [DESI DR1 access](https://data.desi.lbl.gov/doc/access/)
