# Real-space Fisher covariance on the equal-shell subspace

The scalar symmetry factor in the implemented C13/C15 Fisher contraction
has an exact interpretation within the shell-center Gaussian model. Let
(G_t) be the permutations that preserve the ordered shell triple (t),
and let (Q_t=|G_t|^{-1}sum_{gin G_t}Pi_g) average their action on the
tracer-labelled components. This average is an orthogonal projector.
Equal-shell power blocks are identical, so
(K_t=P_1otimes P_2otimes P_3) commutes with (Q_t). With
(a_t=V_z/N_t), the equal-shell Wick block is (a_t|G_t|K_t Q_t).
It has pseudoinverse (Q_tK_t^{-1}/(a_t|G_t|)) because the shot-noise
term makes the individual power blocks positive definite.

Each real-space derivative (D) in the pinned C13/C15 loops satisfies
(Q_t D=D). The primordial and projection terms are products of the
matching leg responses, and the scale-dependent-bias term sums over
all three leg placements. The C13 common bias derivative has the same
leg symmetry. The projected Wick pseudoinverse therefore gives the
same Fisher contraction between these derivatives as the implemented
inverse of (a_t|G_t|K_t). The full covariance matrices differ on the
non-invariant subspace.

The [C15 replay](paper-2_equal_shell_covariance.py) checked each of six
Fisher contractions on all 2,330 triangle bins with CAMB 1.6.0. It also
formed a dense Wick matrix and compared its pseudoinverse against the
scalar-factor calculation for one representative contraction per
symmetry class. Errors in that comparison are divided by the geometric
mean of the two projected quadratic forms.

| Shell pattern | Triangle bins | Projector rank | Maximum derivative asymmetry relative to its largest component | Representative dense contraction error |
| --- | ---: | ---: | ---: | ---: |
| Scalene | 781 | 125 | 0 | (1.67	imes10^{-9}) |
| Isosceles | 1,429 | 75 | (3.51	imes10^{-16}) | (2.04	imes10^{-11}) |
| Equilateral | 120 | 35 | (3.80	imes10^{-16}) | (6.72	imes10^{-10}) |

Run the script with the pinned release's Paper 2 scripts directory and an
output JSON path. The [receipt](paper-2_equal_shell_covariance.json)
includes the recomputed Fisher matrix. An independent Codex referee
checked the projector proof and the pinned real-space derivative forms.
The result supplies no test of finite-shell averaging, survey-window
coupling, connected covariance, or actual forecast accuracy.

[Pinned C13 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c13_independent_bounce_fisher.py)
· [Pinned C15 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c15_channel_native_fisher.py)
