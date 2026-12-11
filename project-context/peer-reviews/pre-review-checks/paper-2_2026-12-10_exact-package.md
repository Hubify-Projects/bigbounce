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

## Referee disposition

The original board evaluated v1.7.130. Its dispositions describe v1.7.131 as closing numerous editorial findings while leaving three essential scientific issues open. The paper needs a claim boundary for the reconstruction from previously published vertices, a justification for the asymmetrical use of squeezed-limit consistency relations, and an explicit survey and covariance specification for the Fisher ladder. These results verify package and numerical details for preparation of a successor revision. They do not close those three findings or authorize submission. [Existing dispositions](https://github.com/Hubify-Projects/bigbounce/blob/45a8b71b6e88b294e38403428518cd493491d373/project-context/peer-reviews/DISPOSITIONS/P2.md)
