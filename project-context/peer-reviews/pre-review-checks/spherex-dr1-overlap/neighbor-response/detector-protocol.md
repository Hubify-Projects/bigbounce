# Six-detector transfer check

Use the first frozen galaxy in development tile 20714. For each of the six
detectors, take the existing official DR1 wide row whose central wavelength
is nearest that detector's median in the returned spectrum. Break ties by
publisher identifier. Ignore fluxes, flags and errors in selection. Require
one exact identifier match per selected row in the frozen SIA2 footprint
metadata. Declare six exposure IDs before downloading pixels. Request the
same 0.02 degree cutouts as in the original field, with a 4.3 MB payload
limit per file. Do not replace an unavailable row.

Apply the original point-source transfer test without changing any offsets,
masks, background models, normalization, or the 0.25-error tolerance for
a 10-error neighbor. Report pass counts across directions for each detector.
One exposure per detector probes the earlier detector-1 result. It cannot
characterize the full detector field, establish catalogue thresholds, or
estimate blank flux. No validation tiles or redshift values are used.
