# Six-parameter CMB profiles and a DESI DR2 distance check

Four selected cosine-ALP histories were evaluated with the same six cosmological parameters and two calibration parameters as flat ΛCDM. The CMB-only scores remain close after the parameter fit. At those CMB best fits, the four histories all predict a worse fit to the released DESI DR2 BAO distance vector. The difference is largest for the cases whose CMB fits favor a lower Hubble rate.

![The selected ALP histories shift the profiled CMB score only slightly while their DESI distance scores change by more.](profile-and-bao.png)

## Results

| Draw | Fitted H₀ (km/s/Mpc) | CMB score increase | DESI BAO score increase |
| --- | ---: | ---: | ---: |
| ΛCDM | 67.562 | +0.00 | +0.00 |
| 78555 | 66.666 | +1.98 | +24.00 |
| 91551 | 66.623 | +2.34 | +25.86 |
| 8244 | 66.874 | +1.29 | +17.07 |
| 17751 | 67.239 | +0.12 | +3.02 |

Positive differences indicate worse fits relative to the ΛCDM CMB optimum. Higher-resolution readback changed the relative CMB scores by at most 0.012 and the BAO scores by at most 0.0063.

## Scope and method

The four draws include the least penalized at fixed cosmology (17751), the largest paired low-multipole Planck rotation-score difference (8244), and both prior Hubble-rate profile pilots (78555 and 91551). Each mass and initial angle stays fixed. For each fit we vary $H_0$, $\omega_b$, $\omega_c$, $\ln(10^9A_s)$, $n_s$, and $\tau$, and adjust the vacuum fraction at every native excited-field trial to recover $H_0$ with zero curvature. The model uses the CAMBER native cosine scalar perturbations. This fit uses unrotated temperature and polarization spectra.

The fitting likelihood contains foreground-marginalized ACT DR6 TT/TE/EE, complementary Planck Plik Lite (TT/TE/EE cutoffs 1000/600/600), Planck low-ℓ TT, and SRoll2 low-ℓ EE. It profiles the release's shared Planck–ACT amplitude calibration with its 0.003 dipole prior and the ACT polarization efficiency. This slice excludes CMB lensing likelihood data. [ACT Lite release](https://github.com/ACTCollaboration/DR6-ACT-lite/tree/627aeafb88ae5ad1aa66b406bea2d65cfa66a27d)

We optimize each model with a local response built from symmetric differences in the exact Boltzmann spectra. Proposed response steps are accepted only if an exact spectrum improves the smooth score. The low-ℓ EE table is interpolated during the cosmological search. At the fitted cosmologies, we re-evaluate the released integer-bin SRoll2 likelihood and reprofile calibration across the table intervals in a local shared-amplitude window. ACT polarization efficiency is profiled analytically from its quartic score. All five local optimization traces met the predeclared small-step or predicted-improvement criterion. The final verification repeats the native evaluations at two numerical resolutions while holding the fitted cosmologies fixed.

For the separate distance check, we evaluate all 13 released DESI DR2 BAO measurements in their published order using the full covariance and each model's own drag horizon. The distances are $D_M=(1+z)D_A$, $D_H=c/H(z)$, and $D_V=(zD_M^2D_H)^{1/3}$. The BAO check evaluates the CMB fits after their parameters are frozen. The released likelihood score is checked against a direct covariance solve. This is the public compressed BAO measurement, separate from BigBounce's held-out DESI mock-catalogue work. [DESI Collaboration DR2 BAO measurements](https://doi.org/10.1103/tr6y-kpc6)

## Interpretation and next test

These are local, conditional profiles of four preselected histories. The ALP mass and angle remain fixed, and the resulting scores carry no confidence interval for the model family. The DESI scores describe predictive performance at the CMB fits. A joint CMB+BAO fit would measure how much of the distance penalty survives after both model families are allowed to trade off the datasets.

## Replay and provenance

Pro CPU and Codex implementation with independent Codex/Astra and Claude Code Sonnet 5.5 review. No RunPod compute. Use CAMBER 925b0960b86e721f37c8ad71cfb8915d29d0d148 and the likelihood data versions in the [preceding CMB replay](https://github.com/Hubify-Projects/bigbounce/tree/72d3ececc68ed8c9ffae856b90de6f5c9d4973f7/research/alp-coupled-polarization-20261206). Additional data hashes are in extra-inputs.sha256. The preceding replay provides even.json and even_score.py. The [stress archive](https://github.com/Hubify-Projects/bigbounce/tree/97065ff7e42a8f08c188dd6340bcbb3dffda1e15/research/alp-linear-stress-20261206) provides draws.npz and coupled_pilot.py.

Set PYTHONPATH to CAMBER, the ACT Lite checkout and those archive directories. Set OMP_NUM_THREADS and OPENBLAS_NUM_THREADS to your allocation before executing.

    python3.12 profile.py draws.npz even.json packages profile-results.json --draw-ids 78555 91551 8244 17751
    python3.12 verify.py draws.npz profile-results.json packages native-results.json --lmax 7300 --accuracy 1.
    python3.12 verify.py draws.npz profile-results.json packages precision-results.json
    python3.12 summarize.py profile-results.json native-results.json precision-results.json summary.json profile-and-bao.png
