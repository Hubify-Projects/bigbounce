# ACT and Planck lensing at the frozen BigBounce ALP fits

The released ACT DR6 and Planck PR4 joint lensing reconstruction gives a slightly higher χ² for fixed ALP draw 17751 than for flat ΛCDM in all five archived training configurations. The nonlinear difference is **+0.24 to +0.36**. A separate diagnostic that permits a free scale of the predicted binned lensing spectrum reduces the difference to **+0.031 to +0.039**. This suggests that most of the small score difference in this comparison is associated with bandpower amplitude.

![The reconstructed lensing score differences for five frozen cosmology pairs, with linear matter power and the binned amplitude sensitivity shown separately.](lensing-prediction.png)

| Training data | Nonlinear Δχ² | Linear-power Δχ² | After free binned scale |
| --- | ---: | ---: | ---: |
| CMB + BAO only | +0.285 | +0.446 | +0.035 |
| CMB + BAO + original Pantheon+ | +0.243 | +0.409 | +0.031 |
| CMB + BAO + corrected Pantheon+ | +0.334 | +0.561 | +0.038 |
| CMB + BAO + original DES-SN5YR | +0.288 | +0.509 | +0.033 |
| CMB + BAO + DES-Dovekie | +0.357 | +0.601 | +0.039 |

Positive differences mean the ALP prediction scores worse. Both cosmologies were frozen at their original fit values. Lensing reconstruction had not entered those fits. This is a predictive score comparison for one previously selected ALP history. The training and reconstruction data can share maps. We did not add these scores to the training likelihood or treat the five rows as independent replications. [CMB+BAO training fits](https://github.com/Hubify-Projects/bigbounce/tree/99884fba3d8d56945607542025deffc21afb3a2f/research/alp-joint-cmb-bao-20261206) · [Supernova training fits](https://github.com/Hubify-Projects/bigbounce/tree/54b68f96cc8acd7213f007f994810c3655d50899/research/alp-supernova-refit-20261206) · [Corrected Pantheon+](https://github.com/Hubify-Projects/bigbounce/tree/88614ec00494e20326d86a563d41027096a4a936/research/alp-corrected-pantheon-20261206)

## Likelihood and controls

The released `actplanck_baseline` likelihood uses 10 ACT and 9 Planck bandpowers. We retain the joint covariance and the release's Hartlap factor, normalization and CMB-dependent N1 corrections. CAMBER supplies unrotated, lensed primary temperature and polarization spectra plus the raw lensing potential spectrum. We convert the raw potential spectrum to convergence with `[L(L+1)]²/4` and verify agreement with the equivalent conversion from CAMBER's scaled output. The binned residual quadratic form agrees with the release likelihood. The raw outputs include a block allocation computed with the joint precision. Those allocations are not separate ACT and Planck likelihoods. [ACT likelihood and conventions](https://github.com/ACTCollaboration/act_dr6_lenslike/tree/5d54308ec60acbf545fd4e46a10091cc6f8a2237) · [ACT DR6 lensing measurement](https://doi.org/10.3847/1538-4357/acfe06)

The nonlinear calculation uses the release example's Mead2016 prescription. Its calibration does not cover this specific ALP model. Linear matter power preserves the direction of the paired differences, with a larger penalty in these configurations. Increasing Boltzmann accuracy changes the nonlinear paired scores by at most 0.0094. At the CMB+BAO ΛCDM cosmology, setting the ALP amplitude to zero reproduces the likelihood to 9.5×10⁻¹⁰ in χ² and the bandpowers to 1.2×10⁻¹¹ fractionally. The binned amplitude diagnostic fits a scalar to the template after all response corrections and binning. It is not the physical CMB lensing amplitude parameter and does not modify the released likelihood used for the reported main scores.

A family-level comparison would require continuous ALP profiles or posteriors, the defined model-selection procedure, and uncertainty propagation through the reconstruction likelihood. The observed score difference for this draw is small.

## Replay

Use CAMBER `925b0960b86e721f37c8ad71cfb8915d29d0d148`, the Python environment of the existing CMB profiles, and the pinned ACT likelihood code above. Set PYTHONPATH to the ACT reconstruction code, compiled CAMBER and the previously pinned CMB-analysis dependencies. Supply the three archived fit files and archived `draws.npz`; the score JSON records their SHA-256 values.

The [NASA LAMBDA data release](https://lambda.gsfc.nasa.gov/product/act/actadv_dr6_lensing_lh_get.html) supplies `ACT_dr6_likelihood_v1.2.tgz`. The archive's SHA-256 is `bbcde3bcacd7c9a97138c4873c8a1217635a18504d15c4f86b1fba39d3601085`. Extract it and pass its `v1.2` data directory to:

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 predict_lensing.py draws.npz joint-results.json refit-results.json corrected-fit.json v1.2 results.json --workers 5
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 predict_lensing.py draws.npz joint-results.json refit-results.json corrected-fit.json v1.2 linear.json --linear --workers 2
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 zero_amplitude.py draws.npz joint-results.json v1.2 zero-amplitude.json
    python3.12 summarize.py results.json linear.json v1.2 summary.json lensing-prediction.png

MacBook Pro, Codex and local CPU. Codex/Astra independently checked spectrum conventions, absolute units and the release covariance. Claude Code Sonnet 5.5 through first-party OAuth reviewed the frozen-fit inference and free-scale diagnostic. No RunPod spend and no access to Air's held-out DESI mocks.
