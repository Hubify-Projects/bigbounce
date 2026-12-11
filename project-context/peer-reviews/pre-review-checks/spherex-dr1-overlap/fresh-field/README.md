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

## Official extraction results

IRSA completed both jobs. Tile 20714 took 725 seconds from its reported start.
Tile 24634 took 479 seconds. With deep-field images disabled, the tool still
returned a mix of DR1 and QR3 wide data. The release labels were explicit in
each output row. The fixed DR1 scope excludes all 250 QR3 rows before scoring.

| DESI bright tile | TARGETID | All returned | DR1 wide | Pass fixed mask | Passing detectors |
| --- | --- | ---: | ---: | ---: | ---: |
| 20714 | 39627887954888877 | 337 | 226 | 161 | 6/6 |
| 20714 | 39627875892073681 | 349 | 230 | 174 | 6/6 |
| 24634 | 39627811417230604 | 236 | 228 | 182 | 6/6 |
| 24634 | 39627817469608474 | 222 | 210 | 75 | 6/6 |

All four frozen development targets were returned. The fixed mask accepts
592 of 894 DR1 exposure rows. Target-level yield ranges from 35.7% to 79.8%.
Each target has at least one passing row in each detector.

The [spectrum receipt](results.json) records every detector denominator.
An independent text parser reproduced all release partitions and detector
counts. The [table digests](spectrum-checksums.json) identify raw and portable
copies of all four original downloads. `prep_tables.py` removes transient
IRSA table-path metadata and trailing padding. A stale export for the second
target in tile 24634 failed the coordinate check. A second download of the same
result after the spectrum pane updated matched the requested target.

![Returned and mask-passing DR1 measurements grouped by the six detectors for each of the four development targets.](dr1-wide-yield.png)

Run `python plot_feasibility.py` with Matplotlib to reproduce the chart.
These are per-exposure rows and can include repeated wavelengths. The results
establish extraction feasibility and illustrate the gap between footprint
coverage and usable measurements. Redshift accuracy and uncertainty
calibration require separate validation. No spectra were retrieved for the 24 sealed targets. The extraction and
replay did not use spectroscopic redshift values.

## Development repeat measurements

The [matching protocol](repeat-protocol.md) selected 149 disjoint pairs within
targets using only times, detector identifiers and approximate wavelength
overlap. The [frozen plan](repeat-plan.json) precedes scoring. Both exposures
passed the fixed mask in 68 pairs, and 81 pairs were rejected without
replacement. An independent text parser reproduced every reported residual
and mask decision from the archived values.

| Sample | Selected | Pass mask | RMS in combined reported errors |
| --- | ---: | ---: | ---: |
| Tile 20714, …88877 | 17 | 8 | 1.345 |
| Tile 20714, …73681 | 50 | 23 | 1.186 |
| Tile 24634, …30604 | 36 | 26 | 0.867 |
| Tile 24634, …08474 | 46 | 11 | 0.849 |
| All four targets | 149 | 68 | 1.045 |

Two of the 68 standardized differences exceed two combined reported errors
in absolute value. None exceed three. The tighter 90% overlap subset
contains 38 passing pairs with RMS 0.969. The 68 accepted pairs use 128
unique exposures, and eight exposures occur in more than one target's pair.
This shared sampling and differences in effective bandpass prevent using
the pooled RMS as a survey-wide calibration.

![Four development targets' repeated flux differences in combined reported error units, plotted by wavelength overlap. The four-target RMS is 1.045. The vertical line marks the 90% overlap subset.](repeat-residuals.png)

Run `python check_repeats.py freeze` and `python check_repeats.py score` with
Astropy and NumPy to replay the [pair and detector results](repeat-results.json).
Run `python plot_repeats.py` with Matplotlib for the chart. Next compare fixed
nearby blank positions using the same exposures and matching rules. The sealed
field and its spectroscopic redshifts remain outside this development screen.

### Sensitivity to target and exposure reuse

Across the four leave-one-target-out samples, the nominal RMS ranges from
0.966 to 1.142 combined reported errors. With the 90% overlap cut, it ranges
from 0.871 to 1.030. Omitting target …08474 changes the median standardized
difference from negative to positive in both samples. Removing every pair
that touches a reused exposure leaves 58 nominal pairs with RMS 1.016 and
30 tightly matched pairs with RMS 0.891. Reuse is counted separately
within each sample using the exact archive exposure identifiers.

These are descriptive sensitivity checks of the same four development
targets. Correlation through shared pointings and calibration can persist
after removing directly repeated exposure IDs. Run
`python check_repeat_sensitivity.py` to reproduce the diagnostics from
the archived repeat results. No new spectra or redshift values were used.

### Detector coverage of the overlap comparison

Among the mask-passing pairs, the pooled scatter is 0.969 for at least 90%
overlap (38 pairs) and 1.134 for below 90% overlap (30 pairs). Detectors 1,
2 and 4 contribute only to the higher-overlap group. Detector 3 contributes
only to the lower-overlap group. Only detectors 5 and 6 have pairs on
both sides of the threshold.

| Comparison | Pairs at or above 90% | Pairs below 90% | RMS at or above 90% | RMS below 90% |
| --- | ---: | ---: | ---: | ---: |
| All pairs, pooled | 38 | 30 | 0.969 | 1.134 |
| Common detectors, standardized | 10 | 16 | 0.816 | 0.803 |
| Common target × detector strata, standardized | 4 | 5 | 0.739 | 0.838 |

For each standardized comparison, both groups use the same stratum weights,
proportional to the combined sample size in each stratum containing both
groups. The RMS is the square root of the weighted mean squared residual.
The pooled contrast changes direction under detector standardization.
The target-by-detector comparison includes only nine pairs and has a
different target mix. The pilot supports designing the next measurement
with both overlap ranges represented in each detector and development
field. It cannot establish a detector-independent effect of overlap on the
reported flux errors. These checks use the same `check_repeat_sensitivity.py`
replay and leave the sealed sample untouched.

![Pair counts by detector and pooled and standardized scatter for both overlap groups. Only detectors 5 and 6 contribute to both groups. The apparent scatter advantage for at least 90% overlap disappears after standardizing by detector.](repeat-detector-overlap.png)

Run `python check_repeat_sensitivity.py > repeat-composition.json`, then
`python plot_detector_overlap.py repeat-composition.json repeat-detector-overlap.png`
with Matplotlib to reproduce the figure.

### Geometry screen for the next paired design

The matching metadata support a disjoint pair in each overlap range in
**9 of 24** development target-by-detector strata. A witness uses four
distinct exposure IDs, with two exposures at 90% or greater overlap and two
at 70% to below 90%. Each pair meets the original same-detector and time-gap
rules. This check enumerates all admissible edges before testing each
stratum for a witness. It uses exposure metadata and does not score fluxes
or apply quality flags to the witnesses.

| Development tile | Target suffix | Detectors with a disjoint witness | Detectors with both ranges in the frozen plan |
| --- | --- | --- | --- |
| 20714 | …88877 | 0 | 0 |
| 20714 | …73681 | 1, 4 | 1, 4 |
| 24634 | …30604 | 2, 3, 5, 6 | 3, 5, 6 |
| 24634 | …08474 | 3, 4, 6 | 3, 4, 6 |

The frozen geometry-first plan already represented both ranges in eight of
these nine strata before the mask. Only two strata retained both ranges
after masking. Across targets, every detector has a geometric witness.
Only detector 4 has a witness in both development fields. A crossed
field-by-detector design therefore needs
additional development coverage. Reserve multiple planned observations
per overlap range and retain quality-rejected pairs as failed measurements.
The witnesses are local to each target and detector. They do not establish
exposure independence across targets or provide validation measurements.

Run `python check_repeats.py overlap-coverage` with Astropy to reproduce the
[geometry receipt](repeat-overlap-coverage.json). A separate parser reproduced
all edge counts and verified the nine witnesses. The existing frozen plan
and scored replay remain byte-identical. The sealed field and its redshift
values were not used.

### Follow-up on newly selected pairs

The [frozen witness photometry](overlap-witness-photometry.md) tests six
additional overlap pairs in three target–detector cells on two development
targets. It uses local fixed-position fits on twelve cutouts. The official
extraction and these local fits have different cohorts and measurement
paths.
