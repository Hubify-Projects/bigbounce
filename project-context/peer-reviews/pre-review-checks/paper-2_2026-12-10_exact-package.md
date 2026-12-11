# P2 v1.7.131 exact-package replay · December 10, 2026 (Pacific)

The archived source compiles to the same visible 12 pages as the served manuscript. The numerical checks below resolve a narrow interpretation of the plotted transmission residual. The existing scientific referee gates remain open.

## Package identity and replay

| Artifact | SHA-256 |
| --- | --- |
| Source archive | `98195c47f3fc6faca3270f037188561760d7817a3f78b7980f2557937ad57d59` |
| Served PDF and repository mirror | `0e7aaf3fc46cad71f63f1d804d4993ad17a95d432076523927ff4afd3fa3dd90` |
| Fresh local PDF | `21d6bc023372476d1327fa549ea4be0528b2df1448bff29fdbbfae4ba44f69db` |

The source archive is byte-identical in both repository locations at commit `45a8b71b6e88b294e38403428518cd493491d373`. HEAD of the canonical serving branch at verification was `486827e90a5dfe22811482b28872452403c9f4ed`. The production PDF matched the repository mirror by direct byte comparison. The archive has a top-level REVTeX document, its matching bibliography, the bibliography database, and two referenced PNGs. All 20 citation keys were present in the included `.bbl` and no entries were unused.

A Pro-local replay ran `pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error 02_full_draft.tex` three times from a fresh extraction using pdfTeX 1.40.29. The final log had zero errors, undefined references or overfull boxes. A `pdftotext -layout` comparison matched exactly. Rendering both PDFs with `pdftoppm -r 115 -png` produced identical file bytes for all 12 page images. The all-page visual audit found no visible clipping, shifted floats or table overflow. The freshly compiled PDF has a distinct binary hash, so use the served PDF hash when requesting review. [Source release](https://github.com/Hubify-Projects/bigbounce/commit/45a8b71b6e88b294e38403428518cd493491d373) · [Served PDF](https://bigbounce.hubify.app/papers/02_full_draft_v1.7.131.pdf)

## Reproducible numerical checks

`exact_shape_analysis.py` at the source release reproduced the overlap on 23,098 triangles. The amplitude ratio is `0.835422939742038`, the shape cosine is `0.981678250405596`, and the equilateral and folded estimates are `−1.9921875` and `−1.125`. This replays the paper's projection from its recorded coefficients. [Projection source](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/exact_shape_analysis.py)

Using `V_vacuum_transmission.rows` from the archived solver JSON, define the endpoint slope as `log(residual_hi / residual_lo) / log(k_hi / k_lo)`. The slope is `4.185824` across `kηB=0.002–0.03` and `5.983407` across `0.01–0.03`. Independent Codex/Astra checked the least-squares slopes as `4.43362` and `5.98383`, respectively. All three adjacent slopes in the larger-wavenumber window are `5.978–5.990`. The ratios `6.94386` and `6.80716` under `P_phase2_postdiction` instead compare the fixed-start coefficient on decreasing the initial density parameter `x0` by a decade. They measure a distinct dependence. The data support approximately sixth-order growth of the vacuum diagnostic on the sampled high-wavenumber window.

At `kηB=0.01`, `|T_c−1|=3.13021184536743×10⁻⁸`. The paper's conversion `(35/16)|T_c−1|` gives `6.847338411741253×10⁻⁸`. The displayed inequality `≤6.8×10⁻⁸` falls below the computed value. The grid and tolerance checks also report nonzero changes in `T_c`. Use an approximate diagnostic (`≈6.85×10⁻⁸`) rather than a strict numerical or physical bound. Make the linear dressed-metric scope explicit in both the assumptions and discussion. [Solver data](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/cubic_bounce_transmission/g1_dressedmetric_ic_close.json)

## Proposed methods text for the sensitivity calculation

Use this specification for the next manuscript revision. The published SPHEREx local-template benchmark, the flat-grid rescaling, the in-house real-space and redshift-space checks, and the in-house nuisance ladder each use different calculations. The nuisance ladder uses the real-space multi-tracer Gaussian model.

The real-space calculation uses five photometric-redshift samples with $\sigma_z/(1+z)=(0.003,0.01,0.03,0.10,0.20)$ and the archived SPHEREx `v28_base_cbe` number densities and linear biases. We use the first six redshift bins with boundaries $(0,0.2,0.4,0.6,0.8,1.0,1.6)$, evaluate the linear spectrum at the midpoint of each bin, and take $f_{\rm sky}=0.75$. In comoving $h^{-1}\,\mathrm{Mpc}$ units, $V_z=4\pi f_{\rm sky}(\chi_{\rm hi}^3-\chi_{\rm lo}^3)/3$. The fiducial linear CAMB model sets $H_0=67.36\ \mathrm{km\,s^{-1}\,Mpc^{-1}}$, $\omega_b=0.02237$, $\omega_c=0.1200$, $n_s=0.9649$, $A_s=2.1\times10^{-9}$ at $0.05\ \mathrm{Mpc}^{-1}$, $\tau=0.0544$, and $\sum m_\nu=0.06\ \mathrm{eV}$. [Tracer input](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/data/galaxy_density_v28_base_cbe.txt) · [Fisher source](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c13_independent_bounce_fisher.py)

| Redshift interval | Volume in $(h^{-1}\,\mathrm{Gpc})^3$ | $k_{\min}$ in $h\,\mathrm{Mpc}^{-1}$ | $k_{\max}$ in $h\,\mathrm{Mpc}^{-1}$ | Triangle bins |
| --- | ---: | ---: | ---: | ---: |
| 0.0–0.2 | 0.5831 | 0.007521 | 0.22 | 521 |
| 0.2–0.4 | 3.3898 | 0.004183 | 0.26 | 417 |
| 0.4–0.6 | 7.3898 | 0.003226 | 0.30 | 390 |
| 0.6–0.8 | 11.4490 | 0.002788 | 0.34 | 360 |
| 0.8–1.0 | 15.0149 | 0.002547 | 0.38 | 344 |
| 1.0–1.6 | 59.7549 | 0.001607 | 0.46 | 298 |

Each bin uses 20 logarithmic shells from $2\pi/V_z^{1/3}$ to $0.2(1+z_{\rm mid})\,h\,\mathrm{Mpc}^{-1}$. The geometric-mean shell centers form ordered triangles satisfying $k_1\leq k_2+k_3$. The 2,330 survey triangle bins are distinct from the 23,098 triangles in the flat-grid template comparison. The photo-$z$ monopole response for sample $X$ is $W_X(k)=\sqrt\pi\operatorname{erf}(k\sigma_{\chi,X})/(2k\sigma_{\chi,X})$, with $\sigma_{\chi,X}=h c\sigma_{z,X}/H(z)$. The power block is $P_i^{XY}=b_Xb_YW_XW_YP_m(k_i)+\delta_{XY}/\bar n_X$. For the 125 tracer-labelled triples, the implemented covariance per triangle is $C_t=s_t V_z(P_1\otimes P_2\otimes P_3)/N_t$, with $s_t=6,2,1$ for equilateral, isosceles, and scalene bin triples and $N_t=V_z^2 k_1k_2k_3\Delta k_1\Delta k_2\Delta k_3/(8\pi^4)$. The code sums $F_{ab}=\sum_{z,t} D_{a,t}^\top C_t^{-1}D_{b,t}$, where $D_a$ is the derivative of the tracer bispectrum with respect to parameter $a$. The covariance is disconnected and Gaussian. The independent redshift-bin approximation, effective window, and absence of connected covariance limit the interpretation to a sensitivity calculation.

The equal-shell Wick block contains a permutation projector. Because the real-space derivatives are invariant under these permutations, its pseudoinverse gives the same Fisher contractions as the scalar-factor inverse used by the code. The numerical audit confirms symmetry across all 2,330 C15 triangle bins. [Proof and replay](paper-2_equal_shell_covariance.md)

For the nuisance ladder, write the shared scale-dependent-bias response as $b_{\phi,X}=b_{\phi,X}^{\rm fid}(1+\beta)$, where $b_{\phi,X}^{\rm fid}=2\delta_c(b_X-1)$ and $\delta_c=1.686$. At the chosen expansion point $f_*=-35/16$, the three derivative columns for $(f_{\rm NL},\beta,A_{\rm GR})$ are $D_{\rm SDB}+D_{\rm prim}$, $f_*D_{\rm SDB}$, and the GR template in the same density basis. The prior acts on the one common fractional bias response $\beta$, with width 0.30 and precision $1/0.30^2$ on its Fisher diagonal. It supplies no per-tracer calibration. Fixing both nuisances uses $F_{00}^{-1/2}$. Marginalizing one nuisance uses the inverse of the corresponding two-parameter submatrix. The two remaining rows use $\sqrt{(F^{-1})_{00}}$ with and without the prior. [Nuisance implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c15_channel_native_fisher.py)

A local CAMB 1.6.0 replay of the release source reproduced the archived bounce Fisher matrix with a maximum entrywise relative discrepancy of $6.31\times10^{-11}$. Independently inverting the matrix gave uncertainties `0.63084433`, `0.69741688`, `0.94134752`, and `5.17306340`, a maximum absolute discrepancy of $1.74\times10^{-9}$ from the archive. The corresponding sensitivities are `3.468σ`, `3.137σ`, `2.324σ`, and `0.423σ` under the same assumed amplitude. Codex/Astra independently reconstructed the four rows and identified the shared prior parameter. These checks reproduce the implementation and its conditional prior dependence. They leave the reliability of the underlying survey covariance outside this result.

The archived real-space ladder leaves the window off the differentiated bias-response leg. Smearing that leg consistently with a fixed-window observed-field model changes the 30% shared-response-prior result from 2.324σ to 0.879σ in the same Gaussian calculation. [Controlled replay and scope](paper-2_photoz_response.md)

For the separately reported redshift-space check, use the angle-dependent Kaiser power $P_i^{XY}$ with $b_X\to b_X+f\mu_i^2$, the tree-level $Z_2$ kernel on the closure leg, and an $8\times8$ Gauss–Legendre by uniform-azimuth orientation rule. The C13/C14 bounce-template comparison changes $\sigma(f_{\rm NL})$ from 0.68835 to 0.44912, a reduction of 34.75% relative to the real-space baseline. Heinrich et al. report an 18% **increase** in uncertainty for an already-redshift-space monopole relative to their full-angular result, equivalent to a 15.25% reduction when going in the opposite direction. These are different comparisons. A fresh C13/C14 run reproduced both bias-marginalized uncertainties within $9\times10^{-12}$ absolute. The targeted reduced-grid $12\times12$ versus $8\times8$ convergence replay changed the bounce uncertainty by $1.412\times10^{-6}$ fractionally. The C14 calculation holds quadratic and tidal galaxy bias fixed and omits Fingers-of-God damping and connected covariance. [Redshift-space implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c14_rsd_multipole_fisher.py) · [Heinrich et al.](https://journals.aps.org/prd/abstract/10.1103/PhysRevD.109.123511)

## Calibration sensitivity of the archived Fisher matrix

The archived C15 matrix implies that the projection-marginalized surrogate
reaches \(2\sigma\) with a shared fractional-bias prior width of 40.2% or less
and \(3\sigma\) with a width of 10.0% or less. These are model-dependent
calibration targets at the fiducial transmitted amplitude \(\lvert f_*\rvert=35/16\).
Their interpretation also depends on the Gaussian covariance and the linearized
nuisance model. The separate published SPHEREx analysis supplies context for the
survey design. [Heinrich et al.](https://doi.org/10.1103/PhysRevD.109.123511)

| Projection amplitude | Widest bias prior for \(2\sigma\) | Widest bias prior for \(3\sigma\) | Sensitivity with bias free | Sensitivity with bias fixed |
| --- | ---: | ---: | ---: | ---: |
| Marginalized | 40.22% | 10.03% | \(0.423\sigma\) | \(3.137\sigma\) |
| Fixed | 44.27% | 17.81% | \(0.489\sigma\) | \(3.468\sigma\) |

After eliminating the projection amplitude when it is free, write the
remaining Fisher entries for \((f_{\rm NL},\beta)\) as \((a,b;b,c)\).
The marginalized information is \(a-b^2/(c+\sigma_\beta^{-2})\).
For each target we equate this to \((S/\lvert f_*\rvert)^2\). Direct inversion
of the original matrix with the resulting prior reproduces all four targets.
An independent Codex calculation agrees. Solving on the fresh CAMB replay
shifts each prior width by less than \(10^{-9}\) in fractional units. With
projection marginalized, allowing the shared bias response to float leaves
1.82% of the fixed-bias Fisher information. The 30% prior in the manuscript
gives \(2.324\sigma\).

![Two curves showing how sensitivity declines as the shared bias prior broadens, with lower sensitivity when the projection amplitude is marginalized.](paper-2_calibration_sensitivity.png)

The archived metadata refers to a product-amplitude prior and additional Wick
permutations. The actual implementation varies one common fractional response
\(\beta\), with derivative \(f_*D_{\rm SDB}\), and uses an ordered product of the
three leg power matrices with the permutation factor already included. The
calibration targets follow the code and archived matrix. They supply a
quantitative goal for future tracer calibration, conditional on the model.
[Archived matrix](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/outputs/c15_channel_native_fisher.json)
· [C15 implementation](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/research/focused_paper_source_integration/scripts/c15_channel_native_fisher.py)

Reproduce from the archived JSON with
`python paper-2_calibration_sensitivity.py c15_channel_native_fisher.json`.
Add `--plot paper-2_calibration_sensitivity.png` to regenerate the figure.
The calculation took 0.15 seconds on the Pro CPU.
[Replay script](paper-2_calibration_sensitivity.py)

Holding the mean response calibration at 30% while allowing 29 active
tracer–redshift responses to differ lowers the conditional sensitivity from
2.324σ to 1.277σ when those relative responses are unconstrained.
[Calibration freedom, independent checks, and replay](paper-2_response_calibration.md)

## SPHEREx DR1 development checks

The official extraction returned all four planned development targets.
The fixed quality mask retained 592 of 894 DR1 exposure rows, with at least
one retained row in each of the six detectors for every target.
[Official extraction counts and figure](spherex-dr1-overlap/fresh-field/README.md#official-extraction-results)

In a separate check, local fixed-position fits succeeded on twelve cutouts
covering ten parent pointings. The six preselected same-detector pairs span
two development targets and three detector cells. Their signed differences
are all within 1.414 combined diagonal formal errors. The D2 and D5 tight
pairs share pointing times. [Frozen pair plan, score, figure and replay](spherex-dr1-overlap/fresh-field/overlap-witness-photometry.md)

These checks establish retrieval and measurement feasibility for the
chosen development positions. Photometric redshift accuracy and error
coverage require held-out measurements. Survey covariance and tracer
response require separate calibration. The forecast significance is
unchanged.

## Referee disposition

The original board evaluated v1.7.130. Its dispositions describe v1.7.131 as closing numerous editorial findings while leaving three essential scientific issues open. The paper needs a claim boundary for the reconstruction from previously published vertices, a justification for the asymmetrical use of squeezed-limit consistency relations, and an explicit survey and covariance specification for the Fisher ladder. These results verify package and numerical details for preparation of a successor revision. They do not close those three findings or authorize submission. [Existing dispositions](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/project-context/peer-reviews/DISPOSITIONS/P2.md)
