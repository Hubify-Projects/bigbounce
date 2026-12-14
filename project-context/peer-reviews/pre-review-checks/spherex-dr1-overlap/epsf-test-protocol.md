# Single-exposure SPHEREx point-template feasibility check

Use the first pinned DR1 cutout and its public DESI coordinate. Fix the position before fitting. Use the nearest detector-zone ePSF, sampled at native centers with zero fill outside the documented grid and normalized to unit sum on the image before masking. Use only finite pixels with positive variance and either no flags or solely SOURCE bit 21.

Fit signed amplitude with inverse-variance weights and a local background. Compare constant and plane background models. Require both fits to have full rank and each condition number below 10,000. Report per-model residual chi-square, diagonal-noise uncertainty and the shifts caused by excluding SOURCE-flagged pixels and evaluating offsets of ±0.25 pixels along each axis. If excluding SOURCE pixels leaves no identifiable fit, record that loss explicitly. Try the two source-position background fits before examining diagnostic offset positions.

With fixed RNG seed 2718, repeat 2,000 synthetic plane-background trials using the same diagonal variance and a 3-sigma template amplitude. Report bias and empirical 1-sigma coverage. Require normalized bias within 0.1 and coverage within 0.04 of 0.683 to accept this implementation check. Then inject the same amplitude into the actual cutout and verify incremental recovery is linear to numerical precision.

The result is a point-template diagnostic in surface-brightness-sum units. It cannot validate morphology, source deblending, flux calibration, pixel covariances, or redshift. No confidence claim follows from the diagonal-noise amplitude alone. Next scale only after selecting random-sky controls, spectroscopic train/test partitions and a single calibrated extraction path.
