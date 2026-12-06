# Supernova predictions at frozen BigBounce ALP fits

The four selected cosine-ALP histories score slightly better than the corresponding flat ΛCDM fits on two supernova releases used outside the CMB and CMB+BAO fits. The gains are modest, and they vary with both the training data and the supernova compilation.

![Paired supernova scores and conditional score noise for four fixed ALP draws.](supernova-prediction.png)

## Fixed-fit score differences

Each number is the ALP minus ΛCDM supernova χ². Negative values favor the fixed ALP prediction. Each column compares models trained on the same data.

| Draw | Pantheon+ after CMB | Pantheon+ after CMB+BAO | DES-SN5YR after CMB | DES-SN5YR after CMB+BAO |
| --- | ---: | ---: | ---: | ---: |
| 78555 | −0.93 | −0.60 | −2.85 | −1.23 |
| 91551 | −0.96 | −0.60 | −2.96 | −1.24 |
| 8244 | −0.79 | −0.52 | −2.29 | −1.07 |
| 17751 | −0.69 | −0.96 | −1.79 | −1.90 |

All five CMB+BAO fits had a higher supernova χ² than their respective CMB-only fits in each compilation. The supernova scores are conditional on the archived cosmologies and do not measure a detection or exclusion. The previous CMB+BAO relative χ² penalties span 0.54 to 9.47 for the same histories. In particular, 17751 warrants a separately reported supernova-inclusive refit to measure how this tradeoff moves with all cosmological parameters free. Treat Pantheon+ and DES-SN5YR as separate checks because their light curves and calibration can overlap.

## Inputs and calculation

We froze the six parameters of the [CMB-only profiles](https://github.com/Hubify-Projects/bigbounce/tree/a919d3714b4408e3cc1837ccb5496c699bc84962/research/alp-cmb-parameter-profile-20261206) and [CMB+BAO profiles](https://github.com/Hubify-Projects/bigbounce/tree/99884fba3d8d56945607542025deffc21afb3a2f/research/alp-joint-cmb-bao-20261206), including the four archived ALP masses and angles. Neither supernova likelihood entered those fits. We re-evolved the flat CAMBER background at the archived Hubble rate, and evaluated the model distance as `D_L = (1 + zHEL)(1 + zHD) D_A(zHD)`, with distances in Mpc.

[Pantheon+](https://github.com/PantheonPlusSH0ES/DataRelease/tree/82af1443540fa9e046c317545c9b93cbbad573f8/Pantheon%2B_Data) contributes 1,590 light curves with `zHD > 0.01`. We use `m_b_corr` and the full released covariance, masked along both axes before factorization. [DES-SN5YR v1.2](https://github.com/des-science/DES-SN5YR/tree/95cf14c8e057ef3c2d6bf72ae22cf0d5ee796e1c/4_DISTANCES_COVMAT) contributes 1,829 rows with positive `zHD`. We add `MUERR_FINAL²` once to the diagonal of its additional systematic covariance. This is the original DES-SN5YR release, identified by its tag and input hashes.

We remove one free magnitude offset for each survey and model by projecting the Cholesky-whitened residual orthogonally to the whitened constant vector. No Cepheid calibration enters the calculation. In these units, if `d` is the difference between two fixed predictions after projection and `r₀` is the projected ΛCDM residual, the contrast is `dᵀd − 2r₀ᵀd`. Its conditional noise standard deviation is `2||d||` for Gaussian noise with the released covariance and fixed predictions. These bars describe repeated supernova observations under that model. They omit training-fit uncertainty, additional systematics, and model selection. The release bias corrections also retain their fiducial-model assumptions.

The independent quadrature of `c/H(z)` agrees with the CAMBER comoving distance to within 5.4×10⁻⁶ fractionally. Raising background accuracy from 1.0 to 1.3 changes the paired scores by less than 1.1×10⁻⁵. The direct covariance score, projected score, magnitude-shift control and paired contrast identity passed.

## Replay

Use CAMBER `925b0960b86e721f37c8ad71cfb8915d29d0d148` and the Python environment of the CMB profiles. Set PYTHONPATH to the compiled CAMBER and ACT Lite checkouts and the CMB-profile, coupled polarization and linear stress archive directories. The linear stress archive supplies `draws.npz`. Save `Pantheon+SH0ES.dat` as `data/pantheon.dat` and `Pantheon+SH0ES_STAT+SYS.cov` as `data/pantheon.cov`. Save `DES-SN5YR_HD.csv` as `data/des.csv` and `STAT+SYS.txt.gz` as `data/des.cov.gz`. `supernova-results.json` has their SHA-256 values and the unrounded outputs.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 predict_supernova.py draws.npz profile-results.json joint-results.json data supernova-results.json
    python3.12 plot_supernova.py supernova-results.json supernova-prediction.png

The MacBook Pro ran the analysis on CPU with Codex. Claude Code Sonnet 5.5 independently reviewed the score, covariance and inference boundaries through first-party OAuth. No RunPod jobs were started. This analysis uses released observational data and does not use Air's held-out DESI mock catalogues.
