# Which public CAMELS boxes can repeat the response test?

The public first-generation IllustrisTNG and SIMBA 1P, CV and LH manifests contain one seed with the same five-amplitude sweep: **67**. The CV sets share **27 matched seeds** between the two models, all at the fiducial amplitude 0.8. Each LH set has 1,000 seed values for 1,000 cosmology/feedback designs. None supplies within-seed amplitude variation.

The CV pair can measure fluctuations in abundance and cross-model abundance differences at the same initial conditions. This cannot establish the sampling distribution of a finite-difference response. A controlled across-seed response test needs several matched-phase amplitude perturbations. A separate LH regression would estimate a conditional mean derivative under the chosen model and extrapolation checks.

Run `python3 manifest-audit.py` to obtain and compare all six official manifests over HTTPS. The exact byte digests, row counts and matching results are in [the manifest receipt](manifest-receipt.json). The matching key uses every numeric field except the varied amplitude and includes the initial-condition seed. Only the first-generation releases for these two models and three sets were checked.

[CAMELS parameter manifests](https://camels.readthedocs.io/en/latest/parameters.html) · [Simulation-set definitions](https://camels.readthedocs.io/en/latest/suites_sets.html)
