# Fresh-field SPHEREx extraction pilot

The [fixed protocol](protocol.md) defines a geometry- and brightness-selected
DESI DR1 sample with two development fields and one sealed field. The target
queries project coordinates, photometry and identifiers. The eligibility
criteria use the DESI galaxy classification and quality flag. The queries
do not retrieve spectroscopic redshift values.

| DESI bright tile | Role | Catalog eligible | Six-detector footprints | Submitted to extraction |
| --- | --- | ---: | ---: | ---: |
| 20714 | Development | 89 | 24 of 24 | 2 |
| 24634 | Development | 137 | 24 of 24 | 2 |
| 20123 | Sealed | 161 | 24 of 24 | 0 |

The eligibility lists are disjoint by DESI TARGETID. The 72 screened targets
all have footprint metadata in all six SPHEREx wide detectors. Footprint
coverage by itself gives no usable-flux count or constraint on redshift.

The [receipt](frozen-fields.json) records each query payload size and
SHA-256, the target selection order, and the detector footprint counts.
The six ADQL files reproduce the exact queries. The spectrum submission
tables and sealed roster are pinned in [roster-sha256.txt](roster-sha256.txt).
[Original CSV checksums](submitted-crlf-sha256.txt) cover the CRLF files used
for the initial freeze and submission. The checked-in CSVs use LF with the
same columns and values.

Run `python freeze_fields.py` with Astropy in an isolated copy to replay
selection and archive checks. At the initial run, the rounded wall time was
40.5 s and the public archive transferred 35,062,549 bytes of metadata.
The NOIRLab service declined the initial ADQL spatial function. The recorded
queries use enclosing boxes and Astropy's great-circle filter, preserving
both angular selection radii. Source archives can change their payloads.

Two official point-source multi-object jobs were submitted on December 11,
2026, at 19:29:41 and 19:30:04 UTC, in the order shown in the table. Both
request all six detectors with no time restrictions and the deep-field
collection disabled. Only the four frozen development positions were sent
for extraction. This receipt records submissions. Extraction results and
eligibility under the spectral mask are tracked separately.

Sources are the [DESI DR1 database](https://data.desi.lbl.gov/doc/access/database/),
[NOIRLab TAP service](https://datalab.noirlab.edu/data/desi),
[IRSA data access](https://irsa.ipac.caltech.edu/spherex-archive-documentation/spherex-data-access/)
and [IRSA spectrophotometry tool guide](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html).

When the official downloads are available, place each source's original
IPAC spectrum table in `official-download/tile-TILE-TARGETID.tbl` below this
directory. Run `python assess_spectra.py` with Astropy and NumPy. It checks
table positions, catalog, deep-field flag, units, detector identity and
duplicate exposures before applying the fixed mask. Its JSON represents
missing tables explicitly. Counts are per-exposure spectral measurements
and can include repeated wavelengths. The prior development spectrum
replayed at 13 eligible rows out of 15 in one detector.

## First returned field

IRSA completed tile 24634 in 479 seconds after the reported start. The two
spectra contain 236 and 222 rows. The tool returned DR1 and QR3 together,
despite deep-field images being disabled. All returned rows are wide. Keeping
the fixed DR1 scope removes 8 and 12 QR3 rows before eligibility scoring.

| DESI target | All returned | DR1 wide | Pass fixed mask | Detectors with at least one passing row |
| --- | ---: | ---: | ---: | ---: |
| 39627811417230604 | 236 | 228 | 182 | 6/6 |
| 39627817469608474 | 222 | 210 | 75 | 6/6 |

The [spectrum receipt](results.json) resolves per-detector counts. An
independent text parser reproduced both release partitions and all detector
counts from the original table values. The [content digests](spectrum-checksums.json)
identify both downloaded files. The checked-in copies remove transient
IRSA table-path metadata and trailing padding. The second spectrum's UI
initially exported a stale first-target table, which the coordinate check
correctly rejected. The retried export matched the second target.

![DR1 rows returned and rows that passed the fixed mask, grouped by six detectors for each of the first two returned targets.](dr1-wide-yield.png)

These are repeat-capable per-exposure rows. The reduced yield for the second
target is directly visible across the detectors. Neither exposure counts
nor finite positive errors establish independent wavelength channels or
photometric-redshift performance. No sealed-target extraction or labels were
accessed.
