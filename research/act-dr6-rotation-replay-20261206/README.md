# ACT DR6 polarization rotation replay

A local replay reproduced the published ACT DR6 rotation angle to the
paper’s displayed precision, **0.215° ± 0.074°**. It uses five ACT bands,
the released EB and TB spectra and their covariance, and fits residual
intensity-to-polarization leakage. The three fits reuse the same data.
Their uncertainty estimates depend on the calibration prior.
[Diego-Palazuelos and Komatsu](https://doi.org/10.1103/pbc3-t52s)

| Instrument angle prior | Rotation | Standard error |
| --- | ---: | ---: |
| 90% correlation within each array | 0.21535° | 0.07381° |
| Independent angle priors | 0.20762° | 0.05882° |
| 90% correlation within each frequency | 0.21598° | 0.07321° |

This reproduces the ACT-only analysis with a constant rotation model.
The joint ACT–Planck baseline and the test of a time-dependent axion-like
particle model are tracked in the [joint input inventory](joint-inputs.md).

## Replay and provenance

The [upstream estimator](https://github.com/pdp79/act_dr6_analysis/tree/fccbe165e60a37ff436275180f7f046985515d42)
was used without changing its source content. The
[input hashes](inputs.sha256) pin the NASA LAMBDA data, and the
[complete result](act-only-result.json) records fit statistics and time.
The three fits took about 104 seconds of fit time on the Pro’s CPU.
[NASA LAMBDA data files](https://lambda.gsfc.nasa.gov/product/act/act_dr6.02/act_dr6.02_pspipe_sacc_get.html)

The estimator uses unsigned 8-bit indices in the covariance slices.
NumPy 2.5.5 wrapped an index of 5 times 57 to 29 and the run failed while
loading the covariance. Under the paper’s NumPy 1.26.2, the product
returned 285. The replay pins NumPy 1.26.2 and generates the prior files
under that interpreter.

    python3.12 -m venv .venv
    .venv/bin/python -m pip install --target "$PWD/replay-deps" -r requirements-replay.txt
    export PYTHONPATH="$PWD/replay-deps"
    export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2
    bash prepare-inputs.sh "$PWD/.venv/bin/python"
    .venv/bin/python -S replay_act_only.py

The input archive is 413 MB compressed. The recipe keeps the source
downloads and checks all four hashes before use.
