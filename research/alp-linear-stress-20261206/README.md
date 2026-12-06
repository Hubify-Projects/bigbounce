# Linear ALP stress on a fixed CMB metric

The previous ACT and Planck calculations used a spatially homogeneous, evolving rotation. This calculation adds the ALP field's linear response to the fiducial CAMB metric. It uses the 58 initial angles, masses and couplings selected in the earlier radiation-inclusive scan. It re-integrates the homogeneous field as a spectator on the same fixed flat ΛCDM expansion used for the CAMB metric. The earlier selection belongs to the coupled radiation-inclusive background.

## Fixed-metric response

At recombination the largest sampled $|\delta\rho_a/\delta\rho_c|$ is about $5.4\times10^{-12}$. The late response is larger, reaching about **0.72%** around today at the lowest sampled wavenumber, $10^{-4}\,\mathrm{Mpc}^{-1}$. At $0.03\,\mathrm{Mpc}^{-1}$ the largest post-recombination density ratio is about $1.6\times10^{-5}$. These are stress ratios rather than changes to the underlying matter or polarization spectra.

One of the 58 draws, 78555, reaches about **1.0021%** in the fixed-background energy-fraction diagnostic and yields the strongest density response. Keeping only the 57 draws below 1% on the fixed background gives a similar largest sampled ratio, **0.71%**. The background change shifts the recombination rotation by up to about **0.0011°** relative to the earlier coupled histories.

![The strongest ALP density response develops late and falls with increasing wavenumber.](linear-stress.png)

[Summary](summary.json) · [Fine sampling of the three envelope-setting histories](dense-verification.json)

## Coupled CAMBER pilot

Two selected draws were also run through CAMBER's native EarlyQuintessence Einstein–Boltzmann solver with the same cosine potential. We held the standard parameters and spatial flatness fixed and adjusted the cosmological constant to match $H_0=67.36\,\mathrm{km\,s^{-1}\,Mpc^{-1}}$. Draw 78555 gave the largest sampled fixed-metric stress. Draw 91551 gave the largest stress among the 57 histories that stayed below the 1% fixed-background energy cut.

| Draw | Maximum absolute TT change | Maximum absolute EE change | Linear matter power change at $k=0.03\,\mathrm{Mpc}^{-1}$ today |
| --- | ---: | ---: | ---: |
| 78555 | 1.50% | 2.58% | −2.55% |
| 91551 | 1.52% | 2.61% | −2.88% |

TT and EE compare lensed scalar spectra over $30\leq\ell\leq1000$ against the same-accuracy flat ΛCDM control. The numbers include changes to the homogeneous expansion, metric perturbations and lensing. The calculation held the rotation at zero and used no observational likelihood or cosmological parameter refit. These comparisons establish that the fixed-metric stress ratio alone is insufficient to characterize the observable impact of restoring the ALP to the Einstein–Boltzmann calculation.

The independent background integrator matches CAMBER's expansion to a fractional error below $9\times10^{-7}$ on the sampled grid for both draws. Both zero-amplitude controls reproduce TT and EE to better than $3\times10^{-8}$ fractionally. The spectral and matter-power diagnostics pass the alternate accuracy settings in the [coupled-run results](coupled-pilot-both.json).

![Coupled ALP pilot compared with flat ΛCDM, showing an oscillating multipole-dependent shift in both TT and EE.](coupled-pilot.png)

## Equation and measured quantities

Use CDM-comoving synchronous gauge, $N=\ln a$, $E=H/H_0$, $\mu=m_a/H_0$, $u=\delta\theta_k$, $p=\dot\theta/H_0$, and $v=\dot u/H_0$. The axion potential is $m_a^2 f^2(1-\cos\theta)$ with $f=M_{\rm Pl,reduced}$. CDM continuity gives $h_N=-2\delta_{c,N}$. The scalar equation is

$$
u_N=v/E,\qquad
v_N=-3v-\big[(ck/aH_0)^2+\mu^2\cos\theta\big]u/E+p\,\delta_{c,N}.
$$

The density and pressure diagnostics divide the respective scalar perturbations by the CDM density perturbation in the same gauge,

$$
\frac{\delta\rho_a}{\delta\rho_c}
 = \frac{pv+\mu^2\sin\theta\,u}{3\Omega_{c0}a^{-3}\delta_c},
\qquad
\frac{\delta P_a}{\delta\rho_c}
 = \frac{pv-\mu^2\sin\theta\,u}{3\Omega_{c0}a^{-3}\delta_c}.
$$

We enforce a positive CAMB denominator on the metric grid. Zero initial $u,v$ in the early radiation era approximate the metric-sourced regular mode and exclude a separate primordial ALP isocurvature mode. The refined run starts at a higher redshift and integrates the equivalent (N)-derivative equations with denser metric interpolation and tighter tolerances. With the driving term removed, the zero-perturbation control stays zero.

The fixed-metric calculation reports six specified wavenumbers and five reporting epochs. Its post-recombination density envelope uses the solver's sampled redshift grid, and its ratios are specific to CDM-comoving synchronous gauge. The coupled pilot includes ALP stress in the metric equations for two draws. Testing the full selected set against observations requires coupling the evolving rotation to those metric and matter solutions and profiling the cosmological, foreground and calibration parameters. [Synchronous-gauge conventions](https://arxiv.org/abs/astro-ph/9506072) · [Scalar-field perturbation equations](https://arxiv.org/abs/2201.10238)

## Reproduction and provenance

Pro CPU, Codex implementation. Codex/Astra checked the synchronous source, normalization and scope independently. Pro Claude Code Sonnet 5.5 confirmed the trace forcing and the stress terms in a blinded derivation review. The isolated calculation used no RunPod compute.

Set PYTHONPATH to the compiled CAMBER checkout at `925b0960b86e721f37c8ad71cfb8915d29d0d148`. Python 3.12.12, NumPy 2.5.5, SciPy 1.18.1, SymPy 1.14.0 and Matplotlib 3.11.2 provide the numerical environment. Download `histories.npz` from the earlier transfer archive for the rotation cross-check. `draws.npz` contains only the 58 matched draws, selected with the earlier radiation-history fraction criterion.

    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 solve.py draws.npz baseline.npz
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 solve.py draws.npz refined.npz --refine
    python3.12 summarize.py baseline.npz refined.npz histories.npz summary.json linear-stress.png
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 dense_verify.py
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 coupled_pilot.py --figure coupled-pilot.png > coupled-pilot-both.json

[Prior radiation-inclusive selection](https://github.com/Hubify-Projects/bigbounce/tree/7479458e2a8d8d03bd5dde0a4f52755f1541cd46/research/alp-radiation-expansion-20261206) · [Polarization transfer and histories](https://github.com/Hubify-Projects/bigbounce/tree/a75753cc275909422828cda6e9c698cdd91670b8/research/alp-polarization-transfer-20261206) · [ACT polarized comparison](https://github.com/Hubify-Projects/bigbounce/tree/2069bedcbca71b927d2fd13303a6b199c89244a1/research/alp-act-polarization-20261206)
