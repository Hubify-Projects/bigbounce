# BigBounce ALP rotation through the CMB polarization source

**The evolving rotation changes the large-angle polarization template much
more than it changes the Planck fit.** In 58 selected axion-like particle
(ALP) histories, the large-angle $EB$ amplitude projected onto a matched
constant-rotation template ranges from **2.5% to 97.0%**. The conditional
Planck PR4 low-multipole score differs by **0.005 to 0.311** in magnitude
at zero added detector rotation. Every time-dependent prediction in this
set scores slightly lower than its constant control.

![The predicted low-multipole EB amplitude spans 2.5% to 97.0% of the constant-angle template while all paired differences in the conditional Planck score stay below 0.32 in magnitude.](polarization-transfer.png)

## From field histories to polarization

We started with the 58 draws that passed the previous full-history 1%
energy cap and ACT–Planck summary-band comparison. Their masses span
$-32.36$ to $-30.05$ in $\log_{10}(m_a/\mathrm{eV})$. CAMBER rotates
the polarization source along the line of sight using each draw's
continuously evolved angle. Each control uses the same draw's rotation
at the fixed fiducial visibility peak, $z=1088.8$. The polarized transfer
calculation uses a common flat $\Lambda$CDM source cosmology and holds
its parameters fixed. It does not incorporate the ALP's backreaction
in the perturbation solver. [Prior BigBounce result](https://github.com/Hubify-Projects/bigbounce/tree/7479458e2a8d8d03bd5dde0a4f52755f1541cd46/research/alp-radiation-expansion-20261206) · [CAMBER study](https://arxiv.org/abs/2611.37678)

The amplitude is a signed projection with $(2\ell+1)$ weights in
$D_\ell$ space, using the whole $\ell=2$–20 band. For $\ell=600$–1500,
the total weighted RMS difference relative to the control norm is at
most $6.9\times10^{-6}$ for $EB$ and $1.1\times10^{-5}$ for $TB$.
These are spectrum comparisons without experimental covariance weights.

Both signs of a constant angle reproduce the analytic constant-rotation
identities for unlensed and lensed $EB$ and $TB$ to relative RMS below
$4\times10^{-15}$. The constant-table and constant-parameter controls
agree within $8\times10^{-8}$ in the tested range. Increasing CAMBER
accuracy settings from 1.0 to 1.4 and raising the computed maximum
multipole from 1800 to 2200 changes the largest paired Planck-score shift
by less than $9\times10^{-6}$ across all 58 draws and the three fixed
detector-angle cases.

## Conditional comparison with Planck data

We evaluated the public PR4 LoLLiPoP $EE+BB+EB$ likelihood for
$\ell=2$–30 using the lensed spectra in raw $\mu\mathrm K^2$ units.
A direct likelihood call supplies the parity-odd $EB$ spectrum.
It reproduced the release's zero-rotation test score, 101.326 versus
101.33, and verified both signs of an added calibration rotation against
CAMBER. We profile the released Planck amplitude calibration $A_\mathrm{Planck}$
for each prediction, with its Gaussian prior centered at 1 with standard
deviation 0.0025. We compare the resulting $-2\log L$ plus the prior
penalty within each pair. [LoLLiPoP likelihood and test](https://github.com/planck-npipe/lollipop/tree/768a2b045b5ad633af29e992d66ae9b88a3f09fa)

| Assumed additional common detector angle | Evolving minus constant score |
| --- | ---: |
| −0.10° | −0.301 to −0.005 |
| 0° | −0.311 to −0.005 |
| +0.10° | −0.321 to −0.006 |

The detector rotations are fixed stress cases. The paired comparisons
condition on the fiducial source cosmology and the 58 preselected
histories, including the rotation-band selection. They show little
separation on the observed low-multipole data under these assumptions.
They provide no evidence ratio, calibrated significance, mass exclusion,
or independent confirmation of the summary-band result. The full
ACT–Planck polarized likelihood, a calibration and foreground inference,
and a coupled ALP perturbation calculation remain open.

## Replay and provenance

The MacBook Pro ran the complete scan twice on CPU, using CAMBER at
925b0960b86e721f37c8ad71cfb8915d29d0d148 and forutils at
6741ac4f49657a52f41d98d5500513b669162d46. GNU Fortran 14.2.0 compiled
CAMBER. The Planck likelihood package is version 4.1.2 at the linked
commit. We used Python 3.12.12, NumPy 2.5.5 and SciPy 1.18.1. No RunPod
compute was used.

The [histories](histories.npz) and [lensed spectra](lensed-spectra.npz)
contain the numerical inputs to the likelihood replay. Array axes in
the spectra file are draw, constant or evolving, multipole, then
$TT,EE,BB,TE,EB,TB$. Spectra are stored as $D_\ell$ in $\mu\mathrm K^2$.
[Transfer results](transfer-result.json) · [Planck scores](planck-score.json) · [Resolution summary](summary.json)

Build the pinned CAMBER release and install the pinned LoLLiPoP package.
Set PYTHONPATH to include the CAMBER checkout and the installed likelihood.
In the input directory, place the LoLLiPoP data tarball under its
original filename and extract it into a data subdirectory. The archive
URL and verified SHA-256 are in [data sources](data-sources.txt).

    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 transfer.py histories.npz all58 --controls --workers 4
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python3.12 transfer.py histories.npz all58-precision --controls --accuracy 1.4 --lmax 2200 --workers 4
    python3.12 planck_score.py planck-input lensed-spectra.npz planck-score.json
    python3.12 planck_score.py planck-input all58-precision/spectra.npz planck-precision.json
    python3.12 plot.py transfer-result.json planck-score.json polarization-transfer.png

Codex/Astra reviewed transfer conventions and numerical controls. Pro
Claude Code Sonnet 5.5 reviewed the scope of the inference. The signed-in
Grok Bot reviewed the paired score design. Its serving model was not
displayed. Its own interpretation omitted that the score uses observed
Planck data and misidentified the redshift interval where these
trajectories diverge. Those statements were excluded.
