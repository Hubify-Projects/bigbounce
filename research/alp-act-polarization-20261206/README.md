# ACT DR6 comparison of evolving and constant axion rotation

**The ACT DR6 polarization fit barely changes when the rotation evolves
with redshift for these 58 selected axion-like particle (ALP) histories.**
Using 1,990 released $EB$ and $TB$ data points, the largest difference
in the penalized fit score was **0.000050**. The fitted rotation amplitude
shifted by less than **0.000001°** across both calibration priors.
Each history is compared with its own constant-rotation control at the
same fiducial recombination visibility peak, $z=1088.8$.
[ACT DR6 polarization analysis](https://doi.org/10.1103/pbc3-t52s)

![Separate comparisons for ACT DR6 and the earlier Planck PR4 low-multipole calculation. ACT score differences are shown in units of one hundred-thousandth, and the two panels use independent vertical scales.](act-planck-scores.png)

| ACT instrument-angle prior | Fit for sky rotation | Largest score change |
| --- | --- | ---: |
| 90% correlation within each array | Free amplitude | 0.0000498 |
| 90% correlation within each array | Fixed to the history | 0.0000455 |
| Independent angles | Free amplitude | 0.0000400 |
| Independent angles | Fixed to the history | 0.0000261 |

The largest covariance-weighted distance between the two raw predictions,
holding the nuisance parameters and the rotation at its physical value
fixed, is $4.83\times10^{-5}$. This is the norm of the whitened difference
between the predictions, in the fixed experimental covariance. It is
a template-distance diagnostic, without calibration of a detection probability.

## Fit and checks

CAMBER computed lensed spectra through $\ell=8050$. The ACT bins use
multipoles through $\ell=7925$, with the last bin centered at 7525.5.
We used the released $D_\ell$ binning and data ordering, including the
cross-covariance of $EB$ and $TB$. The constant controls obey the
analytic rotation identities for both spectra. We reproduced the prior
independent residual-design fit to 0.21507962° with the released fiducial
templates. [CAMBER method](https://arxiv.org/abs/2611.37678) · [Independent ACT replay](https://github.com/Hubify-Projects/bigbounce/tree/a7644f6c0767b0a343b88e4b4c2b72ea05ffaf3a/research/act-calibration-sensitivity-20261206)

We replace only the cosmological rotation column of the original linear
design. The templates are normalized by the matched signed angle in
radians. The observed-spectrum calibration columns and fiducial leakage
templates are shared within each pair. Both fits profile the five
instrument angles and five leakage parameters. The main score is the
spectral residual quadratic plus the Gaussian calibration-prior penalty.
It uses the same covariance frozen at the converged nominal reference
fit, so the determinant cancels in the paired comparison.

For the largest score differences, rerunning the angle-dependent
covariance iteration gives 0.00005003 with a free rotation and 0.00004610
at the model's physical rotation. The change in the log determinant at
these fitted points is smaller than $3\times10^{-7}$. For the four
higher-resolution checks, the largest change in a paired score is
$2.28\times10^{-6}$. These iterations
check the stability of the estimator. They are not a separate numerical
optimization of a parameter-dependent Gaussian likelihood. A known
positive rotation injected into the binned templates tests the radian,
degree and $EB/TB$ mapping end to end. The recovered shift was
0.031° for both the constant and evolving templates.

## Scope

The prior sample was selected using the full-history energy ceiling and
the published ACT–Planck summary interval. ACT data therefore overlap
with the information used to select the draws. All transfer calculations
hold the fiducial flat $\Lambda$CDM source cosmology fixed. The separate
Planck PR4 low-multipole scores are shown for comparison without summing
the two likelihoods. The complete joint polarized-data likelihood and
a self-consistent axion perturbation calculation remain open.
[Planck PR4 companion calculation](../alp-polarization-transfer-20261206/README.md)

## Replay

The [binned templates](act-templates.npz) store signed lensed $EB/TB$
predictions in $\mu\mathrm K^2$ as $D_\ell$. The axes are draw, constant
or evolving, $EB$ or $TB$, and then ACT bin. The archive includes fit
records for both resolutions and both calibration priors.

Prepare the [pinned ACT data and legacy NumPy environment](https://github.com/Hubify-Projects/bigbounce/tree/a50eab0dff6a1a483cadc3f36092a0a4d7ddaed9/research/act-dr6-rotation-replay-20261206).
Use the unchanged independent residual-design scripts from the linked
ACT replay. Set PYTHONPATH to the ACT replay directory, its replay-deps,
and the folder containing that replay's direct.py and run.py.

    OPENBLAS_NUM_THREADS=2 python3.12 -S score.py act-templates.npz act-score-verified.json
    OPENBLAS_NUM_THREADS=2 python3.12 -S score.py act-precision-templates.npz act-precision-verified.json
    OPENBLAS_NUM_THREADS=2 python3.12 -S injection.py act-templates.npz injection.json

To regenerate the template archive, use the companion transfer script
with the same histories. The baseline used CAMBER accuracy 1.0 and
$\ell_\mathrm{max}=8050$. The precision check used accuracy 1.3 and
$\ell_\mathrm{max}=8500$ for draws 35296, 40316, 50571 and 75962.
Pass its result.json and spectra.npz to bin_templates.py. Use plot.py
with the ACT scores and the companion Planck scores to render the figure.

Codex/Astra reviewed the binning, angle normalization and score.
Claude Code Sonnet 5.5 reviewed interpretation and numerical controls.
All work ran locally on the Pro's CPU. No RunPod compute was used.
