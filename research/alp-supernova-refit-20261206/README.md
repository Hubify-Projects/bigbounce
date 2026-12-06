# BigBounce ALP joint CMB, BAO and supernova profiles

Adding supernova data to the fit moves one fixed cosine-ALP history from a small CMB+BAO penalty to a small joint-score gain. This holds for three separate choices of supernova release. The gain is smaller for the updated DES-Dovekie reduction than for the original DES-SN5YR sample. The reductions also change sample membership and covariance, so this comparison cannot attribute the difference to calibration alone.

![CMB, BAO and supernova contributions to the paired score by release.](supernova-refit.png)

## Paired likelihood scores

Each row is a separate fit. Numbers are ALP draw 17751 minus flat ΛCDM at each model's optimum, evaluated using the released CMB likelihood at higher numerical resolution. Negative differences favor the ALP history.

| Supernova release | CMB | BAO | Supernovae | Joint |
| --- | ---: | ---: | ---: | ---: |
| Pantheon+ (original) | +0.73 | −0.20 | −0.89 | −0.35 |
| Original DES-SN5YR v1.2 | +0.63 | −0.19 | −1.72 | −1.28 |
| DES-Dovekie | +0.72 | −0.23 | −1.10 | −0.62 |

The frozen CMB+BAO fits differed by +0.54 before adding supernovae. At those fixed fits, the DES supernova score difference was −1.90 for the original release and −1.24 for Dovekie. After joint refitting those differences are −1.72 and −1.10. The residual CMB penalty matters in both comparisons. [Frozen CMB+BAO fits](https://github.com/Hubify-Projects/bigbounce/tree/99884fba3d8d56945607542025deffc21afb3a2f/research/alp-joint-cmb-bao-20261206) · [Frozen supernova predictions](https://github.com/Hubify-Projects/bigbounce/tree/0b2e4d7a25d433fb629047ab664cb23d265399f8/research/alp-supernova-prediction-20261206)

These local profiles compare one ALP history with the ΛCDM control. They do not measure a detection, exclusion, or Bayes factor. The two DES releases are reductions of the same survey and Pantheon+ can share low-redshift measurements and calibration with DES. Read the rows as sensitivity to the choice of supernova input. Do not add the scores across rows. Comparison to corrected Pantheon+, CMB lensing and a continuous ALP parameter search remains open. [DES-Dovekie paper](https://doi.org/10.1093/mnras/stag632) · [Corrected Pantheon+ paper](https://arxiv.org/abs/2607.24443)

## Method and verification

Each model varies the same six cosmological parameters and two CMB calibrations. ALP mass and initial angle stay fixed. The CMB likelihood combines ACT DR6 Lite with complementary Planck Plik Lite, Planck low-ℓ TT and SRoll2 low-ℓ EE. BAO uses all 13 released DESI DR2 compressed distances and their covariance. The selected supernova likelihood profiles one magnitude offset with no Cepheid prior.

Pantheon+ keeps 1,590 light curves above zHD = 0.01 with its released full covariance. Original DES-SN5YR uses 1,829 rows and adds MUERR_FINAL squared once to the diagonal of the released supplemental systematic covariance. DES-Dovekie uses 1,820 rows and the released full precision matrix. We unpack the upper triangle in release order and use the transposed lower Cholesky factor to whiten residuals against that precision. No diagonal is added to Dovekie. All three use the CMB-frame Hubble-diagram redshift for the distance and the heliocentric redshift in the luminosity-distance prefactor. [Dovekie release inputs and code](https://github.com/des-science/DES-SN5YR/tree/c9a4fcafc4cbd19bd750dee47fc76194a45c181f/4_DISTANCES_COVMAT)

Each trial recalculates native spectra and distances. The optimizer uses symmetric local responses and accepts a step only if exact recomputation improves the objective with interpolated SRoll2. We evaluate the final cosmology using the released discrete SRoll2 table and reprofile calibrations at three numerical resolutions. Raising the final numerical accuracy from 1.25 to 1.45 changed the paired joint scores by at most 0.0091. All six local profiles reached the stopping criterion from both starts. At accuracy 1.25, the alternate starts moved the paired scores by at most 0.035. The ALP best-fit Hubble rate was about 0.21 km/s/Mpc lower than the paired ΛCDM rate in each comparison. The direct Dovekie quadratic form and whitened score agree to 2.3×10⁻¹³ or better at the reported fits. Before moving the parameters, the refits reproduce the previous Pantheon+ and DES-SN5YR fixed-fit scores to 6.9×10⁻¹³.

## Replay

Use the pinned runtime and inputs from the frozen CMB+BAO and supernova archives. The original supernova data directory uses the preceding archive's filenames. In a separate Dovekie directory, save the pinned `DES-Dovekie_HD.csv` as `dovekie.csv` and `STAT+SYS.npz` as `dovekie.precision.npz`. `results.json` provides SHA-256 values for all supernova inputs, the draws and the starting fits. Use the archived ACT/Planck and BAO likelihood input hashes for the other data.

Include the compiled CAMBER and ACT Lite checkouts and the prior ALP linear stress, coupled polarization, CMB parameter profile and frozen supernova archives on PYTHONPATH. The MacBook Pro ran the work locally on CPU without RunPod. Air's DESI mock data are outside this comparison.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 refit.py draws.npz joint-results.json packages original-data dovekie-data results.json --workers 5
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 refit.py draws.npz joint-results.json packages original-data dovekie-data alternate.json --workers 3 --alternate-start
    python3.12 verify_fit.py draws.npz supernova-results.json results.json dovekie-data verification.json
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 readback.py draws.npz results.json packages original-data dovekie-data high-readback.json
    python3.12 summarize.py results.json alternate.json high-readback.json summary.json supernova-refit.png

See the [review provenance](REVIEW-PROVENANCE.md) for provider and model details.
