# Coupled ALP polarization and the Hubble-rate profile

The coupled ALP models fit the parity-even CMB spectra more poorly than flat ΛCDM when the cosmology is held fixed. Allowing only $H_0$ to move removes most of that penalty in two selected draws. Meanwhile, fits to the observed parity-odd spectra still show very little separation between an evolving rotation and a matched constant rotation.

![Three panels show the parity-even fixed-cosmology penalties, their reductions in two Hubble-rate profiles, and the much smaller paired rotation-score differences.](coupled-likelihoods.png)

## Parity-even CMB

On all 58 draws, with physical densities and primordial and reionization parameters held fixed, the unrotated coupled models increased the ACT plus complementary Planck score by **24.57 to 123.02** against flat ΛCDM. Each model adjusted the shared dipole calibration and the ACT polarization efficiency. With only $H_0$ additionally profiled, the conditional penalties for the two earlier coupled pilots dropped substantially.

| Model | Score minus equivalently treated ΛCDM, fixed $H_0$ | Score minus equivalently treated ΛCDM, profiled $H_0$ | Profiled $H_0$ (km s⁻¹ Mpc⁻¹) |
| --- | ---: | ---: | ---: |
| Flat ΛCDM | 0 | 0 | 67.232 |
| ALP draw 78555 | +119.85 | +1.81 | 66.453 |
| ALP draw 91551 | +123.02 | +2.16 | 66.443 |

The score uses the ACT DR6 foreground-marginalized TT/TE/EE likelihood and the Planck Plik Lite cuts complementary to ACT (maximum multipoles 1000/600/600), plus Planck low-ℓ TT. It profiles the shared ACT–Planck calibration with the release’s 0.003 prior and the ACT polarization efficiency. This evaluation excludes Sroll2 low-ℓ EE, BAO, and CMB lensing likelihood data. The released ACT bandpowers have nonzero window weights only through ℓ=6325. We evaluated the final rate minima at ℓ=8050 and zero-padded only multipoles with no support. The higher cutoff shifted the relative profiled scores by less than 0.02. [ACT DR6 Lite release](https://github.com/ACTCollaboration/DR6-ACT-lite/tree/627aeafb88ae5ad1aa66b406bea2d65cfa66a27d)

## Matched rotation test

For each draw, CAMBER evolved a native cosine scalar with $f=M_{\rm Pl,reduced}$ and zero spatial curvature. We adjusted the vacuum fraction to keep the specified $H_0$, then read the field from the initialized native background. The evolving rotation uses the archived sign convention $\beta(z)=\alpha_{\rm em} C[\theta(z)-\theta(0)]/(4\pi)$. The constant control uses the same perturbed scalar model and matches its rotation at the maximum of the recombination visibility. The native angle and tabulated angle controls reproduce analytic constant rotation with both signs. The calculation rotates a homogeneous source in time. It does not propagate anisotropic rotation sourced by the scalar perturbations.

For the 58 draws at fixed $H_0$, the largest absolute change in the ACT DR6 $EB+TB$ penalized residual score was **0.000046** across both instrument priors and both rotation-amplitude modes. The largest fitted-angle change was below **0.000001°**. For the independent Planck PR4 LoLLiPoP EE+BB+EB score the evolving-minus-constant difference ranged from **−0.311 to −0.005** at zero added detector angle and reached magnitude **0.321** under the tested additional ±0.1° rotation. Five higher-accuracy reruns changed the paired ACT and Planck scores by at most **0.0000022** and **0.0000053**, respectively. [ACT DR6 rotation data and estimator](https://arxiv.org/abs/2509.13654) · [Planck PR4 LoLLiPoP](https://github.com/planck-npipe/lollipop/tree/768a2b045b5ad633af29e992d66ae9b88a3f09fa)

Re-running both selected ALP histories at their profiled rates leaves the largest ACT paired score shift below **0.000029** and the largest Planck paired shift below **0.289** across the tested angle cases. The parity-even profile used zero rotation, and the parity-odd templates were then evaluated at the resulting rates.

The coupled comparisons condition on preselected histories. The two ACT evaluations share experiment provenance, so their scores are kept separate. The $H_0$ profiles use two selected draws and hold the other cosmological parameters fixed. A multi-parameter likelihood analysis with calibration, foregrounds and external consistency data is needed to interpret model support.

## Replay and provenance

The Pro ran CAMBER at 925b0960b86e721f37c8ad71cfb8915d29d0d148 on CPU. Codex/Astra independently reviewed the native field, rotation convention, release likelihood cuts, ACT window support and scope of the rate profile. Claude Code Sonnet 5.5 independently checked the permitted inference. Its calibration comment was superseded by direct inspection of the release YAML, which ties the shared Planck and ACT amplitude calibration. No RunPod compute was used. The two working checkouts and the held-out DESI lane were outside this work.

Set PYTHONPATH to the compiled CAMBER checkout and the directory of the companion [coupled perturbation archive](https://github.com/Hubify-Projects/bigbounce/tree/97065ff7e42a8f08c188dd6340bcbb3dffda1e15/research/alp-linear-stress-20261206), which contains draws.npz, coupled_pilot.py and solve.py. The independently reproduced, pinned [ACT rotation replay](https://github.com/Hubify-Projects/bigbounce/tree/a50eab0dff6a1a483cadc3f36092a0a4d7ddaed9/research/act-dr6-rotation-replay-20261206), [ACT template scripts](https://github.com/Hubify-Projects/bigbounce/tree/2069bedcbca71b927d2fd13303a6b199c89244a1/research/alp-act-polarization-20261206) and [Planck score scripts](https://github.com/Hubify-Projects/bigbounce/tree/a75753cc275909422828cda6e9c698cdd91670b8/research/alp-polarization-transfer-20261206) supply the release likelihoods and preparation instructions.

    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 coupled_rotation.py draws.npz full
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 coupled_rotation.py draws.npz precision --lmax 8500 --accuracy 1.3 --only 8244 50571 54364 78555 91551
    python3.12 even_score.py packages full/spectra.npz even.json --h-profile-draws draws.npz
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 coupled_rotation.py draws.npz refitted --only 78555 91551 --hubble-profiles even.json --signed-check

Pass each run’s spectra.npz and result.json to the existing ACT binning script, then score its binned templates with the prior ACT scorer. Use package_planck.py to create the smaller Planck input arrays. The Planck likelihood needs multipoles 2–30. The included ACT template and Planck spectral files replay the odd scores without repeating the full Boltzmann calculation. The even score can be regenerated from the native full spectra. Use summarize.py to produce the numerical summary and plot.
