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
