# SPHEREx DR1 fresh-field extraction feasibility

Use three separate DESI DR1 main bright tiles. The anchors at ICRS (35°, 5°)
and (150°, 2°) are development fields. The anchor at (210°, 10°) is the
sealed validation field. These anchors are fixed by sky geometry before
fetching target rows, spectra or redshift labels. The original three objects
around (56°, −9°) remain development-only controls and are excluded.

For each anchor choose the nearest observed main bright tile within 8° by
SkyCoord great-circle separation. Break ties by tile ID. Retain galaxies within
0.45° of the selected tile center using DESI's primary tile result, ZWARN zero,
positive g/r/z Legacy Surveys inverse variance and observed r flux of at least
13.1825674 nanomaggies (approximately r = 19.7). Join photometry by TARGETID.
Never select or return the redshift columns in this phase. Reject cross-field
TARGETID duplicates. Order each field by SHA-256 of the string
`spherex-dr1-fresh-field-v1:TARGETID`, then enumerate eligible targets in that
order. The first 24 targets with all six DR1 wide detector footprints make up
each field roster. Preserve coverage failures and do not lower the optical or
archive filters if a field has fewer than 24.

For the extraction feasibility test, use the first two targets in each
development roster. Submit each field as a separate IRSA multi-object job, with
DR1 wide coverage, all detectors and the fixed point-source model. Record
the requested and returned targets separately. A usable detector measurement
has finite flux, positive finite total uncertainty, and absence of flags
other than SOURCE. Report how many of the six detectors have usable
measurements for every requested target. The point-source morphology is fixed
for this operational test. Extended-source fitting and deblending remain
separate science checks.

Do not request held-back spectroscopic redshifts, train photometric models or
score redshift accuracy in this phase. The sealed field roster is a public-data
selection independent of the separately custodied DESI matched mocks.

Sources are the [DESI DR1 database](https://data.desi.lbl.gov/doc/access/database/),
[NOIRLab TAP service](https://datalab.noirlab.edu/data/desi),
[SPHEREx DR1 spectral images](https://doi.org/10.26131/IRSA678),
and the [IRSA Spectrophotometry Tool](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html).
