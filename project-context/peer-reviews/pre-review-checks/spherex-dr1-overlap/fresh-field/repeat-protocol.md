# Development spectra repeatability screen

Use the four frozen development spectra only. For each target, restrict to
DR1 wide output and consider same-detector exposures separated by at least
0.02 d. Approximate each band by its reported central wavelength plus or minus
half its effective bandpass width. This interval is a matching proxy for the
instrument response. Require intersection over union of at least 0.70.
Sort candidates by descending overlap, then smallest center separation,
then lexical publisher identifiers. Greedily choose disjoint pairs within
each target. Freeze the pairs using the metadata before reading flags or
flux values for scoring. The algorithm favors close wavelength matches.
It does not optimize the number of pairs.

Score each frozen pair once. Both rows must pass the prior nominal mask:
finite flux, finite positive total uncertainty, and flags either zero or
SOURCE-only. Keep rejected pairs in the output without substituting a new
match. Orient each accepted pair from earlier to later, then divide later
minus earlier flux by the quadrature sum of the reported total errors.
Report the denominator, root-mean-square standardized difference, median,
and counts beyond absolute 1, 2, and 3, per target and pooled. Also report a
prespecified tighter geometry subset at overlap 0.90 or greater using the
same selected pairs, and count parent exposures reused across targets.

Disjoint pairs within one target can still share exposures across targets.
Partial bandpass overlap, calibration offsets, background, source morphology,
and noise covariance can each affect scatter. The operational diagnostic
does not fit a noise rescaling or a photo-z model. The next control should
use fixed nearby blank positions in the same detector exposures and repeat
the scoring, preserving the source and blank valid-pair accounting. Keep the
24-target validation field and DESI redshift values sealed.

[IRSA spectrophotometry columns and flags](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html)
