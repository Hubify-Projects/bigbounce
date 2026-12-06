# ACT DR6 sensitivity to absolute polarization calibration

On the same ACT DR6 EB and TB spectra, shifting all five instrument-angle
prior means by **+0.050°** moves the independently fitted sky rotation from
**0.21508° to 0.16559°**. The released fit moves from **0.21535° to
0.16401°**. Adding an independent zero-mean **0.050° standard deviation**
shared by all five instruments instead increases the independent fit's
reported rotation uncertainty from **0.07283° to 0.08787°**. These are
calibration stress tests with assumed offsets and uncertainties. [Released ACT analysis](https://doi.org/10.1103/pbc3-t52s)

| Calibration assumption | Released fit | Independent fit |
| --- | ---: | ---: |
| Nominal prior | 0.21535° ± 0.07381° | 0.21508° ± 0.07283° |
| All prior means +0.050° | 0.16401° ± 0.07381° | 0.16559° ± 0.07283° |
| All prior means −0.050° | 0.26668° ± 0.07381° | 0.26457° ± 0.07283° |
| Add 0.050° common prior standard deviation | 0.21273° ± 0.08920° | 0.21257° ± 0.08787° |

![Both fits move nearly one-for-one opposite a common calibration shift. Adding 50 millidegrees of common uncertainty raises the inferred standard error by about 15 millidegrees.](calibration-sensitivity.png)

## Released normal matrix

At the frozen spectral covariance used for the comparison, the released
normal matrix has a nonzero calibration-angle-to-leakage block and a
numerically zero reverse block. The measured relative asymmetry of the
spectral covariance is below $8\times10^{-17}$. The asymmetry of the
released normal matrix outside the two angle–leakage blocks is below
$10^{-15}$. The source explicitly fills the forward block.
[Released estimator at the tested commit](https://github.com/pdp79/act_dr6_analysis/blob/fccbe165e60a37ff436275180f7f046985515d42/linear_system.py#L450-L462)

Retaining the released right-hand side and filling only the missing
transpose moves the frozen fit from **0.215347° ± 0.073813°** to
**0.215067° ± 0.072831°**. The independent design gives
**0.215080° ± 0.072833°** at the same frozen covariance. Its right-hand
side and forward cross-block agree with the released calculation to
numerical precision. The transpose-only matrix still differs from the
independent matrix by $7.35\times 10^{-5}$ in relative norm after
normalizing each parameter by the square root of its independent normal
diagonal. The largest residual is in the angle–angle block. This bounds
the effect on this fit and leaves other configurations and the joint
ACT–Planck estimator outside the check.

## Methods and scope

The released solver iteratively updates the spectral covariance. The
independent calculation assembles the linear residuals as a dense design
matrix and solves a whitened least-squares problem with the same array
prior, spectra, covariance builder and nuisance parameters. It therefore
isolates the normal-system assembly from the upstream sky and spectral
processing. The baseline direct and released results use the same sky.

With fixed spectral covariance, let $A$ be the released normal matrix,
$S=A^{-1}$, and $P$ the prior covariance of calibration angles. The
mean response is the **row** $g=S_{\beta\alpha}P^{-1}$. The minimum
Mahalanobis displacement that zeros the linearly predicted rotation is
$-\hat\beta Pg^\mathsf{T}/(gPg^\mathsf{T})$. The corresponding distance,
3.29 under this prior, is a local sensitivity measure. With that displaced
prior the released iterative fit gives $\beta=-0.00015^\circ$. The
assumed displacement says nothing about the actual calibration error.
The variance test adds a single shared random offset to the prior
covariance and refits all parameters.

The combined ACT–Planck fit needs verified transfer matrices and split map
products or a verified precomputed joint likelihood. These tests evaluate
the ACT-only constant-angle estimator. A time-dependent axion-like
particle prediction requires an additional polarization transfer calculation.

## Replay and provenance

Prepare the data and pinned Python packages using the
[ACT DR6 input replay](https://github.com/Hubify-Projects/bigbounce/tree/a50eab0dff6a1a483cadc3f36092a0a4d7ddaed9/research/act-dr6-rotation-replay-20261206).
Set the working directory to this archive and add both the prepared
replay directory and its replay-deps directory to PYTHONPATH.

    python3.12 -S run.py released-result.json
    python3.12 -S direct.py direct-result.json
    python3.12 -S isolate.py direct-result.json isolation-checked.json
    python3.12 plot.py released-result.json direct-result.json calibration-sensitivity.png

Use two BLAS threads to reproduce the local execution setup. Plotting
requires Matplotlib. The Pro ran all fits locally on CPU. Codex/Astra
checked the derivative, covariance update and source-level asymmetry.
The signed-in Grok Bot independently advised comparing the transposed
block and the residual design at the same frozen covariance. The
Grok Bot interface did not disclose its serving model. Claude Code
Sonnet 5.5 on the Pro checked the interpretation and separated the
hypothetical prior stress test from evidence of an instrument bias.
