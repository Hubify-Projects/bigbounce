# Photometry on frozen SPHEREx overlap witnesses

Use the twelve distinct DR1 detector exposures in the three paired
witnesses from the first development coverage expansion. The plan fixes
two pairs in each target–detector cell, one at 90% or more overlap and
one from 70% to below 90%. Order comparisons later minus earlier.
The witness exposures represent ten parent pointing identifiers, so
individual pair outcomes can be correlated.

Fetch 0.02-degree archive cutouts with a cap of 4.3 MB per exposure.
Verify checksums, detector ID, target position, local bandwidth,
wavelength and midpoint against the frozen inputs. Use the existing
fixed-position spatial ePSF with the diagonal variance map, a planar
background and the prior SOURCE-only mask. Retain failed fits against
their original denominator. Report the raw brightness-sum difference and
its ratio to the quadrature sum of diagonal errors for each qualified
pair. Do not infer calibrated fluxes, a covariance model, or a
detector-independent effect of overlap from these six comparisons.

The held-out field and DESI redshift labels are outside this test.
The [plan](overlap-witness-cutout-plan.json) is frozen before pixel access.

## Development results

The archive supplied all twelve cutouts (47,439,360 bytes). Two offline
scoring runs from the same FITS and receipt yielded identical JSON. All
twelve fits succeeded. The signed differences below use the combined
diagonal formal error as the unit.

| Detector | Tight overlap | Tight difference | Loose overlap | Loose difference |
|---|---:|---:|---:|---:|
| D2 | 99.96% | −1.356 | 88.28% | +1.413 |
| D5 | 99.99% | −0.682 | 88.87% | +0.439 |
| D1 | 99.97% | +0.831 | 77.27% | −0.756 |

The largest absolute difference was 1.413 combined diagonal errors in
the D2 loose pair. These six selected comparisons are too few to
estimate the effect of overlap on repeatability or the false-alarm rate.
Their purpose is to show that the preselected pairs can be retrieved
and scored with the same fixed measurement.

The [receipt](overlap-witness-cutout-receipt.json) records each FITS
checksum. Run the script's fetch action into a fresh directory and
save its JSON as downloads.json there. Run score on that directory
to reproduce the [results](overlap-witness-cutout-results.json).

![Six signed repeat measurements in detector pairs. The largest absolute difference is 1.413 combined diagonal errors.](overlap-witness-photometry.png)

The shaded region marks ±1 combined diagonal error on the plotted scale.
The D2 and D5 tight pairs share pointing times. Run
`python plot_witness_photometry.py overlap-witness-photometry.png`
with Matplotlib to regenerate the figure.
