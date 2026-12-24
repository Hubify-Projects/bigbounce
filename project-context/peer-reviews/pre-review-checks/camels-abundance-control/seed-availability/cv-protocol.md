# Fiducial CAMELS abundance scatter across 27 paired seeds

Use all published first-generation IllustrisTNG and SIMBA CV manifests, matching the exact 27 seed values. Use z=0 corrected FoF/Subfind catalogs with the same mass units and cuts as the amplitude control. Hold out no seeds and add no imputation. If any catalog identity, seed, header or count validation fails, do not report a complete ensemble.

For each mass cut report the mean and sample SD of counts for each model, the sample covariance between the two models, and the sample SD of paired count differences. Report the standard deviation across seeds rather than standard error across runs when describing field-to-field fluctuations. Apply a descriptive check for sample-floor limitations at the highest cut. These statistics concern fiducial abundance in fixed-size boxes and do not estimate the covariance of the finite-step response.

The three prespecified paired pilot seeds are already recorded. Use four concurrent readers with a 70 MB ceiling on newly fetched range payload. Retain per-catalog ETag, last modified time, source and payload sizes, and the extracted field hash. Reuse pilot receipts only if the hashes and metadata match on replay.
