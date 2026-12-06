# Polarization at the fitted ALP cosmologies

The two histories with large late rotation changes retain the effect after refitting the six cosmological parameters. Their joint primary CMB, distance and reconstruction scores remain substantially higher than flat ΛCDM. The best sampled gravitational fit has very little late rotation drift.

![Rotation differences after each supernova-inclusive fit versus the score difference from flat ΛCDM.](fitted-endpoints.png)

| Nominal mass and scope | Recombination minus z=7.7 rotation | Joint gravity-fit Δχ² |
| --- | ---: | ---: |
| 5.01×10⁻³³ eV, lowest-scoring sampled mass–angle point | +0.00123° | −0.843 to −0.772 |
| 10⁻³¹ eV, large-rotation benchmark | +0.26087° to +0.26088° | +7.376 to +7.399 |
| 10⁻³⁰ eV, large-rotation benchmark | +0.24603° | +11.149 to +11.190 |

Each range compares the two separate supernova fits. The high-mass penalties are driven primarily by primary CMB and BAO. The table is a conditional comparison on sampled histories and does not set an exclusion boundary.

The matched evolving-minus-constant polarization score differences at these fitted cosmologies reached an absolute 0.4033 in Planck LoLLiPoP over the fixed detector angle cases. In the refined ACT calculation the largest absolute observed difference was 0.0000634 including the iterated covariance witness. The largest profiled noiseless ACT shape Δχ² was 1.32×10⁻⁹. The numerical readbacks were stable. These results use the same physical rotation coupling assigned at the reference cosmology, and compare to a constant angle matched at the fitted recombination visibility peak.

Coverage is all ten registered survey–history combinations. The parameter vectors are verified against the actual accepted profiles before comparing the scores. The archived source fits record the same primary/reconstruction covariance approximation as the parent method. The ACT and Planck polarization comparisons remain separate from each other and from the even-CMB, BAO, supernova and reconstruction scores. These calculations do not account for the history-selection procedure or characterize the full mass and coupling family.

[Per-case comparison](endpoint-comparison.json) · [Polarization scores](endpoint-summary.json) · [Original method](METHOD.md)

## Replay

Use the inputs and environment from the reference replay. Place the completed family scan in the registered Pro path and run the fitted endpoint pipeline.

    bash run-local.sh endpoint_batch.py
    bash score-endpoints.sh
    bash run-local.sh compare_endpoints.py
    shasum -a 256 -c endpoint-output.sha256

The archive contains the ACT bandpower templates, Planck low-multipole spectra and both sets of released-data score outputs. No RunPod compute was used.
