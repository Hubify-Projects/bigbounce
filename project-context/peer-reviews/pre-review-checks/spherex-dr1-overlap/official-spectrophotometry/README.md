# Official SPHEREx Band 1 extraction

The IRSA Spectrophotometry Tool returned 15 DR1 Band 1 measurements at the
development position of DESI target 39627568986458862. The run used IRSA's
point-source model, MJD 60891.9–60902.2, and no deep-field images. It spent 76
seconds executing and returned a 5,115-byte spectral table. The [submission
receipt](irsa-official-submission.json) records coordinates, times and checksums.

Before inspecting fluxes, the comparison was fixed to the two wavelength pairs
in the [development repeat receipt](../repeat/paired-fit-receipt.json). We joined
the official rows to the four exact archive publisher identifiers. A pair
qualified if both measurements had positive finite total flux uncertainty, a
nominal flag value (zero or SOURCE only), and at least 70% overlap under a
top-hat approximation based on the provider's wavelength and filter width.

| Development pair | Provider band overlap | Result |
| --- | ---: | --- |
| Approximately 0.856 μm | 94.5% | The second measurement is 7.20 μJy higher. The difference is 0.147 times the quadrature-combined total flux errors. |
| Approximately 0.836 μm | 97.1% | One measurement carries TRANSIENT, SOURCE, HALO and CONTAINS_BAD_PIXEL. The pair is excluded under the nominal flag rule. |

The surviving comparison is a development check for one target in one field.
Its diagonal difference assumes no correlation between the reported errors.
It cannot measure redshift accuracy, uncertainty coverage, deblending, galaxy
morphology, or transfer to other fields. The local ePSF brightness coefficient
and IRSA flux density use different units and extraction models. These numbers
should be compared within their respective pipelines.

Run `python official_repeat_audit.py spherex-dr1-tractor-d1-dev.tbl` from this
directory with Astropy and NumPy. The saved table retains the official rows and
column units. Transient Firefly file and table identifiers were removed from its
header. The [computed replay](official-tractor-receipt.json) matches byte for byte.

Data came from the [SPHEREx DR1 spectral image release](https://doi.org/10.26131/IRSA678).
SPHEREx is a NASA-funded mission run jointly by JPL and Caltech. The [IRSA
Spectrophotometry Tool guide](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/sp.html)
defines the flag values, the total flux uncertainty, and the 20-target batch
limit. An official extraction required no RunPod or new provider credits in
this development test.
