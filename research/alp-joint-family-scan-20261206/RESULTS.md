# BigBounce ALP mass and angle likelihood scan

Twenty-one registered mass–angle points were evaluated separately with corrected Pantheon+ and DES-Dovekie. Both had their lowest sampled joint score near a nominal mass of 5.01×10⁻³³ eV and an initial angle of 0.14730 rad. The improvements versus flat ΛCDM were below one χ² unit. Supernova distances produced the strongest gain. The primary CMB and lensing reconstruction contributions both moved against the ALP at that node.

All 42 nonzero-field fits and the four controls passed the convergence and energy-cap checks. With the alternate starts, a higher-resolution readback evaluates the same final cosmological points. The nominal best point is at the largest sampled angle fraction for its mass and the fitted peak ALP energy fraction is approximately 0.954%. The discrete scan therefore leaves the continuous optimum and behavior close to the 1% boundary unresolved.

![Joint score differences on the 21-point ALP mass and angle grid for each supernova sample.](family-scan.png)

| Supernova sample | Main Δχ² at lowest sampled point | Previously selected draw 17751 | Largest sampled Δχ² |
| --- | ---: | ---: | ---: |
| Corrected Pantheon+ | −0.843 | −0.488 | +11.190 |
| DES-Dovekie | −0.772 | −0.452 | +11.149 |

Negative values favor the sampled ALP over flat ΛCDM. The main best-point CMB, BAO, supernova and reconstruction contributions are +1.080, −0.196, −1.811 and +0.084 for corrected Pantheon+. They are +1.126, −0.291, −1.698 and +0.091 for DES-Dovekie. The three sampled angles at log₁₀(m/eV)=−32.3 ranked first through third for both datasets. The grid at nominal masses from 10⁻³² to 10⁻³⁰ eV scored worse than ΛCDM in both fits. These scores are conditional on the tested histories and the likelihood approximation. Exclusion limits require a calibrated model-family search.

The primary CMB and lensing reconstruction likelihoods are treated as additive and each supernova dataset shares the same external probes. The joint score uses parity-even CMB, distances and reconstructed lensing. At separately fitted cosmologies, the two benchmark high-mass histories still have large late rotation differences and weak ACT and Planck polarization score discrimination. The lower-scoring grid point predicts only about 0.00123° of rotation difference between recombination and z=7.7. [Matched fitted-endpoint polarization comparison](https://github.com/Hubify-Projects/bigbounce/blob/ec57080ce4df5e70ea601022c63a9ad664014a73/research/alp-grid-polarization-20261206/ENDPOINTS.md)

The numerical result supports a provisional profile comparison within the registered grid. An inference about the ALP model family would require a finer analysis of mass and energy fraction, a calibrated treatment of history selection and uncertainty in the physical data and calibration models.

## Robustness checks

The two alternate starts changed the best sampled paired score by at most 0.046 χ². Across all primary grid points, raising accuracy changed the paired scores by at most 0.085. The reference-field energy verification and exact fit parameters are available separately.

At the same best sampled mass and angle, reoptimizing the cosmology with the reconstruction term omitted gives the following conditional comparison. The primary CMB spectra remain lensed in both fits.

| Supernova sample | Without reconstruction Δχ² | With reconstruction Δχ² | Shift from including reconstruction |
| --- | ---: | ---: | ---: |
| Corrected Pantheon+ | −1.061 | −0.843 | +0.218 |
| DES-Dovekie | −0.990 | −0.772 | +0.219 |

The refit without reconstruction uses the same mass–angle point selected by the primary scan. This sensitivity check applies to that point and the flat ΛCDM control. Both start from their reconstruction-inclusive profiles. The [rotation check](fitted-best-rotation.json) retains the original coupling bounds and reproduces the homogeneous band overlap at both fitted starts.

The complete archive includes the [protocol](PROTOCOL.md), [grid](grid.json), [full summary](summary.json), [no-reconstruction fits](omit-reconstruction.json) and raw individual optimizer and numerical readbacks. The [fixed-draw parent fit](https://github.com/Hubify-Projects/bigbounce/tree/1879fc004261f9942cdf6bb3ba4723c81fba1aad/research/alp-lensing-joint-refit-20261206) pins the data and CAMBER dependencies.

    bash run-local.sh scan.py --workers 5
    bash finalize-local.sh
    bash run-local.sh omit_reconstruction.py first-pass-summary.json omit-reconstruction.json
    shasum -a 256 -c fitted-output.sha256

All computations ran on the Pro CPU. An independent Codex/Astra check recomputed all 42 score differences and their component sums from the individual profiles. The method received a first-party Claude Code Sonnet 5.5 review. See [review notes](REVIEW.md).
