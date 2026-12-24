# Development coverage expansion from SPHEREx headers

The four-target pilot left detectors 2, 3, 5 and 6 without both overlap
ranges in tile 20714 and detector 1 without both ranges in tile 24634.
Use the third target in each already-frozen development roster. Inspect
only these missing field–detector combinations. The frozen archive
footprint tables identify the parent images.

Use the existing range reader to recover sky position, filter center,
filter width and exposure time. Check the named host, content range, ETag
and transfer cap. Use five concurrent readers and at most 200 planned
exposures. Each parent is limited to 414,720 bytes. No new cutouts or
image-array measurements are planned. The sealed field and its target
labels are outside this stage.

Keep the previous same-detector rule, the 0.02-day minimum separation and
the same overlap bands, [0.70, 0.90) and [0.90, 1]. For each new
target–detector combination, test whether four distinct parent exposures
permit a disjoint witness with one pair in each band. Report out-of-bounds
or unavailable archive entries explicitly. A positive witness establishes
metadata feasibility only. A null result with incomplete metadata cannot
establish absence of a witness. Retain the previous pre-mask and
post-mask results separately. These positions supplement the development
sample and do not estimate redshift accuracy.

Reproduce the plan with `python expand_overlap_metadata.py freeze PATH_TO_FOOTPRINTS`.
Use the committed plan with `python expand_overlap_metadata.py screen PATH_TO_CACHE`.

## First expansion result

The [frozen plan](repeat-overlap-expansion-plan.json) requested 178
target–exposure positions. All were inside their parent detector images.
The range reads transferred 57,332,160 bytes. Fetching those same files in
full would have transferred 11,636,314,560 bytes.

| Tile | Detector | Pairs at 90% or higher | Pairs at 70% to below 90% | Disjoint witness |
| --- | --- | ---: | ---: | --- |
| 20714 | D2 | 2 | 13 | Yes |
| 20714 | D3 | 0 | 13 | No |
| 20714 | D5 | 2 | 13 | Yes |
| 20714 | D6 | 0 | 13 | No |
| 24634 | D1 | 4 | 8 | Yes |

The two new targets restore geometric coverage in three of the five
previously missing field–detector cells. D3 and D6 in tile 20714 still need
coverage. An independent computation checked all receipt identities, byte
counts, overlap ranges and witnesses. The positions have no accompanying
flux-quality validation.

Verify the [archived result](repeat-overlap-expansion-results.json) without
network access with `python expand_overlap_metadata.py verify repeat-overlap-expansion-results.json`.

## Second expansion freeze

Use the fourth target in tile 20714 for the two unresolved detectors, D3
and D6. The choice follows the remaining coverage gaps from the first
stage. No flux values were used for selection. Apply the same four-exposure
witness and range-reader checks with a cap of 90 parent exposures. The
[second-stage plan](repeat-overlap-expansion-stage2-plan.json) was frozen
before evaluating these wavelengths. Use `--stage 2` for this plan and its
corresponding receipt.

## Second expansion result

All 73 requested positions were inside their detector images. The ranges
transferred 23,656,320 bytes versus 4,777,545,600 bytes for the full files.
Neither detector had a pair above the 70% minimum overlap. Independent
calculation found maxima of 54.4% for D3 and 55.7% for D6 after applying
the same time separation requirement. Adding this target did not fill
either remaining field–detector cell. The result applies to this target and
its available exposures. It does not exclude suitable pairs elsewhere in
the field.

The [stage-two receipt](repeat-overlap-expansion-stage2-results.json)
reproduces without network access using `verify` and `--stage 2`.
