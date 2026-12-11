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
response convention. The matched replay below quantifies its effect.

This is a controlled sensitivity result for a Gaussian real-space
surrogate. It does not supply a measured signal, survey covariance,
or tracer response calibration. The independent published-template
mapping and the contraction-phase amplitude do not enter this change.

[Pinned C15 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c15_channel_native_fisher.py)
· [Pinned C14 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c14_rsd_multipole_fisher.py)

## Matched real-space and redshift-space replay

A separate [C13/C14 replay](paper-2_photoz_rsd_response.py) applies the
same differentiated-leg window in both geometric treatments. These
runs vary the ordinary common bias-amplitude nuisance. They do not
contain the distinct C15 projection and shared-response nuisance ladder.
C14 uses the original 8×8 orientation grid. Each run uses the original
2,330 triangle bins.

| Model | Archived σ, bias fixed | Archived σ, bias marginalized | Windowed σ, bias fixed | Windowed σ, bias marginalized |
| --- | ---: | ---: | ---: | ---: |
| C13 real space | 0.63084 | 0.68835 | 1.90053 | 2.28948 |
| C14 redshift space | 0.41652 | 0.44912 | 1.40390 | 1.64912 |

The relative reduction in the marginalized uncertainty going from
C13 to C14 is 34.75% in the archived pair and 27.97% in the matched
windowed pair. These are comparisons within one surrogate family.
The windowed comparison retains a relative gain in redshift space
while weakening the absolute sensitivity. It supplies no independent
survey covariance or replacement for the published SPHEREx comparison.

The [four-run receipt](paper-2_photoz_rsd_response.json) includes every
matrix entry and the pinned source hashes. A separate Codex reviewer
verified the four C14 uncertainties by reconstructing them from the
two matrices and auditing the variant's call path. The four runs took
29.62 seconds after CAMB imports on a one-thread Pro CPU replay.

## Allowing separate tracer–redshift responses

The [calibration replay](paper-2_photoz_calibration.py) crosses the
window treatment with freedom among the same 29 active tracer–redshift
cells. It adds a 30% Gaussian prior on the common mean of the 29
fractional responses in both variants. The projection amplitude is
marginalized. The second row additionally applies a 30% prior in each
orthonormal relative direction.

| Relative responses | Archived derivative | Windowed derivative |
| --- | ---: | ---: |
| Fixed | 2.324σ | 0.879σ |
| 30% relative uncertainty | 2.269σ | 0.867σ |
| Free | 1.277σ | 0.507σ |

Compressing the cell Fisher matrix to the shared response reproduces
the corresponding three-parameter C15 matrix for each variant. Raising
relative uncertainty relaxes a positive-semidefinite precision term.
The 0.879σ value at fixed relative responses is therefore an upper
limit for this particular fixed-mean-prior family. The replay found no
2σ crossing in that family. These results are conditional on the
prescribed covariance and priors. [Replay receipt](paper-2_photoz_calibration.json)
