# Photo-z window sensitivity of the real-space PNG response

At fixed photo-z window (W_X), choosing an observed field coefficient
(W_X[b_X+f_{\rm NL}b_{\phi,X}/\mathcal M]) gives the differentiated
coefficient (W_X b_{\phi,X}/\mathcal M). The archived C15 response has
the window on both companion legs but omits it on the differentiated
leg. The latter would model an additional response after field
smearing and would require its own physical justification. The
fiducial power at zero PNG alone cannot select between the conventions.

The [replay](paper-2_photoz_response.py) multiplies the existing
per-leg bias derivative array by the existing window array in a second
in-memory C15 module. Each variant evaluates the same 2,330 triangle
bins. The tracer data, photo-z bins, power, covariance, primordial and
relativistic derivatives, fiducial amplitude and 30% prior are fixed.
The change applies to both response directions that share the SDB
derivative in the Fisher matrix.

| C15 nuisance assumptions | Archived differentiated leg | Windowed differentiated leg |
| --- | ---: | ---: |
| Both fixed | 3.468σ | 1.151σ |
| Projection free | 3.137σ | 0.893σ |
| Projection free, 30% shared response prior | 2.324σ | 0.879σ |
| Projection and response free | 0.423σ | 0.398σ |

The 30% prior case is 62.2% lower with the windowed derivative. A
separate Codex reviewer reproduced all eight numbers using Schur
complements from the [recorded matrices](paper-2_photoz_response.json).
Both runs took 1.58 seconds after import on the Pro with CAMB 1.6.0
and CPU thread limits set to one. The equal-shell subspace result
continues to apply because equivalent shell legs receive the same
window. The archived redshift-space code also follows the original
response convention and its results require a separate replay to
quantify an analogous change.

This is a controlled sensitivity result for a Gaussian real-space
surrogate. It does not supply a measured signal, survey covariance,
or tracer response calibration. The independent published-template
mapping and the contraction-phase amplitude do not enter this change.

[Pinned C15 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c15_channel_native_fisher.py)
· [Pinned C14 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c14_rsd_multipole_fisher.py)
