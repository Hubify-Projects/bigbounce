# No catalog-empty blank positions in the fixed development screen

The [fixed protocol](protocol.md) tested eight positions on a 45 arcsecond
ring about each of four development galaxies. An eligible position must have
no Legacy Surveys primary catalog object within 12 arcseconds. Zero of 32
positions passed. The catalog anchor matches each galaxy within 0.024 arcsec.

| Tile | Galaxy TARGETID | Primary catalog rows in box | Largest clearance of the eight trials |
| --- | --- | ---: | ---: |
| 20714 | 39627887954888877 | 242 | 9.69 arcsec |
| 20714 | 39627875892073681 | 198 | 8.51 arcsec |
| 24634 | 39627811417230604 | 262 | 10.66 arcsec |
| 24634 | 39627817469608474 | 336 | 10.38 arcsec |

A NOIRLab TAP query timed out before returning rows. The official Legacy
Surveys viewer delivered four FITS catalogs totaling 2,856,960 bytes.
The box extent and angular selection rule were kept. The [receipt](controls.json)
pins the exact URLs, raw FITS digests, primary-source coordinate projection
digests, and all trial distances. Run `python freeze_blank_controls.py --offline`
with Astropy to replay the published results. Remove the flag to reacquire
catalogs from the original source.

The result measures the limits of this catalog criterion in these four
local neighborhoods. It establishes no infrared background level.
No positions were submitted for spectrum fitting. Define a source-flux
or instrument-response contamination threshold before considering any
replacement control. The 24 held-back targets and their redshift labels
remain sealed.

The [archived neighbor injection experiment](../../neighbor-response/README.md)
tested a 10-error contaminant against the 0.25-error design tolerance.
Offsets of exactly 2 and 2.5 pixels passed this detector-1 replay, while
some directions at 3 pixels failed because the fitted background changed
the target estimate. Use actual exposure response to design the next
control. The experiment supplies no universal clearance radius.
