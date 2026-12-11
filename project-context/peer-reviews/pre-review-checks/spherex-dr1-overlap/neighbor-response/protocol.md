# Point-source leakage into an offset single-source fit

Use the first archived SPHEREx DR1 cutout and the 12 pinned wavelength repeat
cutouts from the original field. They are all development data. Reuse each
cutout's exact target pixel, detector-zone ePSF, nominal pixel mask and
diagonal variance. Study a point source of known injected total amplitude.
Evaluate the same nearest-zone ePSF at the fit center and at offsets of
0, 0.5, 1, 1.5, 2, 2.5 and 3 native pixels. For each nonzero radius use
the eight detector-plane directions at multiples of 45 degrees from +x.
Normalize each template over its full native-pixel support before cropping to
the cutout. Report the fraction remaining on the cutout for both templates.

For each case fit a signed target amplitude with constant background and with
planar background, weighting by the archived inverse variance. Report the
signed fraction of injected neighbor amplitude absorbed into the target
estimate. Check direct injection into the archived image against the analytic
projected-template response. Offset zero must return unit transfer. Exclude
rank-deficient or ill-conditioned designs at the same threshold of 10,000
used in the existing single-source diagnostic.

As a development design tolerance, require less than 0.25 nominal fit errors
of leakage for an isolated neighbor with ten times the nominal fit error in
total flux. This corresponds to an absolute response fraction below 0.025.
Summarize all 13 cutouts, both backgrounds, and the envelope over directions
at each tested radius. A radius passes this local stress test only if every
tested direction and cutout passes for both backgrounds. No assumption of
monotone response or extrapolation beyond 3 pixels is allowed.

This experiment characterizes the archived local estimator for a single
point source. The fixed-zone calculation does not cover spatial PSF change,
extended morphology, simultaneous neighbors, correlated noise, nonuniform
pixel area, or unmodeled emission. Broadband flux can rank likely contamination
but it does not cap the channel flux. A site selection from the 32 fixed
positions must validate actual per-channel offsets with the same exposures
and report missing pairs. The sealed validation field stays outside this work.

[IRSA effective PSF documentation](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/SPHEREx_Expsupp.pdf#page=59)
