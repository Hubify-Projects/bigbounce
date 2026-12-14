# Nearby blank-position development controls

Use only the four previously extracted development galaxies. For each
galaxy, place eight trial positions exactly 45 arcsec away at position angles
0, 45, 90, 135, 180, 225, 270 and 315 degrees east of north. In the same
order, keep the first coordinate with no Legacy Surveys primary Tractor
catalog source within 12 arcsec. The NOIRLab TAP projection timed out before returning catalog rows. The
official Legacy Surveys DR10 viewer returned unpaged FITS catalogs in the
same conservative boxes. Use only primary-object keys and coordinates
from those FITS responses and calculate exact spherical distances. Require
a complete FITS file within the byte cap and a catalog source within
2 arcsec of the development galaxy as a sanity check for table coverage.
This defines a catalog-empty control position. Diffuse emission, infrared
sources below the catalog limit, and image artifacts can remain.

For future extraction, do one control per galaxy. Use the same IRSA
point-source settings. Keep DR1 wide rows only. Join rows by the exact
publisher identifiers in the frozen galaxy repeat plan. At each control
require the same time separation and at least 70% wavelength overlap for
each joined source pair. Report the missing members and both sets of flags.
For any controlled comparison use only the same pairs that pass the
nominal flag and reported-error screen at both positions. No substitute
positions or exposure pairs after looking at amplitudes. Keep all
validation-field positions and spectroscopic labels out of the test.

[NOIRLab Legacy Surveys catalog](https://datalab.noirlab.edu/data/legacy-surveys)
· [IRSA forced photometry](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html)
