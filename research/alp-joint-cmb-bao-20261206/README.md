# Joint CMB and BAO profiles of four BigBounce ALP histories

This is the joint-data follow-up to the [CMB-only fits and out-of-fit BAO check](https://github.com/Hubify-Projects/bigbounce/tree/a919d3714b4408e3cc1837ccb5496c699bc84962/research/alp-cmb-parameter-profile-20261206). The same four cosine-ALP draws and flat ΛCDM control are now fit to the sum of the CMB and public DESI DR2 BAO scores.

![The DESI distance penalty shrinks when BAO enters the fit, and the remaining joint score difference includes a CMB contribution.](joint-tradeoff.png)

## Results

| Draw | Joint H₀ (km/s/Mpc) | CMB score increase at joint fit | BAO score difference at joint fit | Joint score increase |
| --- | ---: | ---: | ---: | ---: |
| ΛCDM | 68.451 | +0.00 | +0.00 | +0.00 |
| 78555 | 68.085 | +6.97 | +1.77 | +8.74 |
| 91551 | 68.073 | +7.56 | +1.91 | +9.47 |
| 8244 | 68.153 | +4.73 | +1.35 | +6.08 |
| 17751 | 68.227 | +0.67 | -0.13 | +0.54 |

At the joint fits the BAO score difference shrank from the CMB-only range of +3.02 to +25.86 to a range of −0.13 to +1.91. Most of the remaining score difference was in the CMB data for each tested draw. The higher-resolution native readback shifted the relative joint scores by at most 0.086. The alternate starts for the weakest and strongest ALP penalties reproduced the smooth joint scores within 0.002.

## Method

We fit $H_0$, baryon and CDM physical densities, primordial amplitude and tilt, and reionization optical depth. We hold each ALP mass and initial angle fixed, evolve its native CAMBER perturbations, and adjust the vacuum fraction to keep flatness and the trial expansion rate. We use unrotated spectra. The CMB score uses ACT DR6 Lite with complementary Planck Plik Lite (TT/TE/EE maximum multipoles 1000/600/600), Planck low-ℓ TT and SRoll2 low-ℓ EE, with one shared ACT–Planck amplitude prior and independent ACT polarization efficiency.

At every trial we recalculate the drag horizon and all 13 DESI DR2 BAO observables, then score them with the released 13-by-13 covariance. We treat the compressed primary CMB measurements and BAO distance likelihood as independent. Model-specific finite differences approximate both spectra and distances during each local optimization step. Acceptance requires a lower score from the exact recomputed spectra and distances, using interpolation of the SRoll2 table during the cosmological search. At the reported cosmologies, the final scores use native integer-bin SRoll2 and reprofile calibration. We compare those same cosmologies at two numerical resolutions. [ACT Lite likelihood](https://github.com/ACTCollaboration/DR6-ACT-lite/tree/627aeafb88ae5ad1aa66b406bea2d65cfa66a27d) · [DESI DR2 BAO likelihood](https://doi.org/10.1103/tr6y-kpc6)

## Interpretation

The BAO measurements enter the joint likelihood in this follow-up. The earlier predictive check remains separate. The joint fit measures how the models trade CMB residuals against BAO residuals when trained on the same data. The selected histories yield local conditional profiles at fixed ALP mass and angle. A mass exclusion or model evidence value would require inference over the full ALP parameter space. Air's held-out mock catalogue investigation is separate from the observational BAO release used here.

## Replay and provenance

Pro CPU, Codex implementation. Codex/Astra and Claude Code Sonnet 5.5 independently reviewed the inference. No RunPod compute. CAMBER version and likelihood data hashes are inherited from the previous archives. Set PYTHONPATH to the compiled CAMBER checkout, ACT Lite checkout, and the prior ALP stress, coupled polarization and CMB parameter profile archive directories.

    python3.12 joint.py draws.npz profile-results.json packages joint-results.json --workers 5
    python3.12 joint.py draws.npz profile-results.json packages alternate.json --only 17751 91551 --alternate-start --workers 2
    python3.12 verify.py draws.npz joint-results.json packages joint-native.json --lmax 7300 --accuracy 1
    python3.12 verify.py draws.npz joint-results.json packages joint-precision.json
    python3.12 summarize.py native-results.json joint-results.json joint-native.json joint-precision.json summary.json joint-tradeoff.png --alternate alternate.json
