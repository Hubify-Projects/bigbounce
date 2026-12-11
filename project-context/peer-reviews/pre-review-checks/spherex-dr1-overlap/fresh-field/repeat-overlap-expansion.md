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
