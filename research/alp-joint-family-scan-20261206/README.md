# ALP mass and angle scan with CMB reconstruction

This is the registered design and independent background verification for a scan of the cosine-potential ALP model. The grid spans the original five-decade mass range, with an extra mass near draw 17751, and includes 21 nonzero mass–angle combinations. Separate fits use corrected Pantheon+ and DES-Dovekie. The science question is whether the even-CMB and distance fit of the fixed draw is typical of nearby and wider spectator histories. [Prior fixed-draw joint fits](https://github.com/Hubify-Projects/bigbounce/tree/1879fc004261f9942cdf6bb3ba4723c81fba1aad/research/alp-lensing-joint-refit-20261206)

The two lowest sampled masses stay below 1% peak energy across the reference angle range. The five heavier nodes have a first 1% crossing at about 0.129 to 0.371 rad. Each angle is a predefined fraction of its mass-specific boundary. Every reference sample passed the conservative cap bound. An independent scalar-field integration on the same non-ALP background reproduced all 21 dense estimates to within 6×10⁻¹⁴ in absolute energy fraction. It uses CAMBER's SI time conversion with the same input mass normalization used by the original fits. That inherited normalization makes the effective solver mass 0.013% above the nominal tabulated mass.

[Protocol](PROTOCOL.md) · [Registered grid](grid.json) · [Independent energy-fraction check](independent-background.json)

## Local replay

Use the pinned dependencies and input files in the [joint-fit archive](https://github.com/Hubify-Projects/bigbounce/tree/1879fc004261f9942cdf6bb3ba4723c81fba1aad/research/alp-lensing-joint-refit-20261206). The launch wrapper is specific to the Pro layout. Regenerate the grid and check its energy fractions before running the likelihood.

    bash run-local.sh design.py
    bash run-local.sh verify_grid.py
    shasum -a 256 -c preflight.sha256
    bash run-local.sh scan.py --workers 5
    bash run-local.sh summarize.py ../alp-lensing-joint-refit/joint-results.json summary.json --figure family-scan.png

The supplied score comparisons are scoped to even CMB spectra, BAO, supernova distances and lensing reconstruction. Polarization rotation and selection-calibrated family inference require further likelihood work. The grids and protocol were fixed before obtaining any nonzero grid-node likelihood result.
