## Paper 2 calibration freedom in the C15 surrogate

The original C15 result uses one shared fractional response for all five tracers and six redshift bins. Rebuilding the per-leg response tensors and whitening each covariance factor independently reproduces the common 3×3 Fisher block to 6.7e−16 relative in the same environment. We keep the Gaussian diagonal-triangle surrogate, cosmology, transmitted fiducial amplitude −35/16 and one marginalized relativistic projection amplitude. Only the response nuisance model changes.

| Fractional-response basis | No relative freedom | 30% width per relative mode | Free relative modes |
| --- | ---: | ---: | ---: |
| Five tracer responses | 2.324σ | 2.204σ | 1.874σ |
| Twenty-nine active tracer–redshift responses | 2.324σ | 2.269σ | 1.277σ |

In both rows the unweighted mean over the stated active responses has a 30% standard deviation. A relative-mode width applies to each orthonormal direction orthogonal to the mean. One tracer–redshift cell has an exactly null derivative and is excluded before defining that mean. The two rows use different definitions of the mean and should each be compared with the shared-response baseline. With a different prior of independent 30% calibration per active cell, the inferred mean uncertainty is only 30%/√29, so the approximately 2.96σ result under that assumption cannot be compared as if the same coherent uncertainty had been held fixed.

![Fisher sensitivity versus relative calibration width, with the coherent mean held at 30% in each response basis. Both curves start at 2.32 sigma and cross two sigma as relative uncertainty grows.](paper-2_response_calibration.png)

These are local Fisher sensitivities for the assumed C15 model. The result shows that an average response calibration alone is insufficient to retain the original sensitivity when relative responses are unconstrained. A survey-specific calibration would need to estimate both the coherent and tracer–redshift response directions, with its covariance carried into a reanalysis. Selection-matched separate-universe response simulations with independent seeds, held-out tracers and a covariance validation against mocks would address the limitation directly.

### Fixed-seed simulation control

Matched-seed CAMELS runs show why the response should be calibrated at survey selection and verified across galaxy-formation models. At the $10^{10}\,M_\odot/h$ stellar-mass cut, the narrow-step finite response is 1.847 in IllustrisTNG and 0.955 in SIMBA. Each response also moves substantially with the step width. [Data, replay, and model comparison](camels-abundance-control/README.md)

### Independent checks and archive corrections

The Grok Bot reviewer reconstructed C15’s matrix using the archived C13 physics primitives and independently inverted the nuisance ladder. With the projection amplitude marginalized, its common-prior widths agreed at 40.22% for 2σ and 10.03% for 3σ. With projection fixed they agreed at 44.27% and 17.81%. The visible reviewer reports matrix agreement within 5.07e−5 relative to the archived environment and machine-level agreement in the algebra derived from the archived matrix. A separate Codex Astra review checked the new tracer derivatives, whitening and coherent-versus-relative precision algebra. On the Pro Mac the new NumPy, SciPy and CAMB replay is CPU-only and finishes in seconds.

The original JSON is immutable historical evidence. Its run hash `45a11203` names a C13 coefficient set [2, 7, 3, −12, −69, 19]; the reproduced archived result uses [3, 1, −9, 5, −33, 9], present at `a61f219eaa` and in the version pinned below. The covariance code uses the ordered product of three tracer-power factors multiplied by the triangle symmetry factor; the archive's additional “+ Wick perms” wording is overly broad for that implementation. The archive's approximately 2–11% comparison with the external 0.7 reference does not apply to its 3×3 marginalized entry, whose published ratio is 1.342. Here the varied response is fractional and dimensionless, with the (f_{\rm NL}) derivative kept separate.

### Replay

Extract the public C15 source and preserved input from commit `45a8b71b6e88b294e38403428518cd493491d373` using `git archive` into a clean directory. Supply its extracted `research/focused_paper_source_integration` directory as `--source`. Run the adjacent `paper-2_response_calibration.py` under Python 3.12 with CAMB 1.6.0, NumPy 2.5.5 and SciPy 1.18.1. Matplotlib 3.11.2 is needed only when passing `--figure`. Set `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` for the reference run. JSON on stdout includes both response curves, the lower-dimensional ladder, the fixed and free limits, and the archived artifact hash.
