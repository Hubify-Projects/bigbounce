# BigBounce ALP rotation histories and polarization scores

Two of five screened ALP histories at the common reference cosmology change their homogeneous rotation by nearly a quarter degree between recombination and z=7.7. At the same time, the released polarization scores barely distinguish the evolving predictions from constant rotations matched at recombination.

![Rotation at recombination and at z=7.7 for five ALP histories, alongside their separate Planck score changes.](polarization-grid.png)

In the right panel, points use zero added detector angle and the short ranges span the −0.1° and +0.1° angle checks. They are sensitivity ranges. A negative score change favors evolution over the matched constant rotation.

| Nominal ALP mass | Recombination minus z=7.7 rotation | Planck evolving minus constant Δχ², zero added angle |
| --- | ---: | ---: |
| 10⁻³¹ eV | +0.25839° | −0.33145 |
| 10⁻³⁰ eV | +0.24790° | −0.30298 |

The largest absolute Planck score change across the five reference points and all three detector angles was 0.34228. The ACT observed-score changes were below 0.000055 across the tested priors, amplitude choices and the iterated covariance witness at the refined accuracy. The largest noiseless ACT shape separation after fitting the constant angle, detector angles and leakage terms was 1.25×10⁻⁹ in the penalized quadratic. That quantifies how closely the constant model can reproduce the evolving template under the tested ACT covariance and calibration treatment.

At the two previously fitted cosmologies for draw 17751, the recombination-to-z=7.7 change was about 0.00107°. The absolute Planck score changes there stayed below 0.0058. Across all seven cases, raising Boltzmann accuracy changed the ACT paired quadratics by at most 0.00000250 and the Planck paired scores by at most 0.00000461. The native signed rotation controls passed in the first fitted draw 17751 case. The noiseless constant injections closed to below 5×10⁻²⁸ in the penalized quadratic.

The two high-mass results are evaluated at the common reference cosmology. They establish a physical rotation difference in these histories and weak score discrimination with these released measurements. The candidate selection and coupling assignment use the earlier rotation band. The scores cannot establish independent evidence for cosmic rotation or for an ALP family. These checks do not cover anisotropic rotation. [Detailed results](summary.json) · [Method](METHOD.md) · [Candidate screen](https://github.com/Hubify-Projects/bigbounce/blob/6d90a414cf3a2c2fcecb3b3e1e1035be0e0914d8/research/alp-joint-family-scan-20261206/ROTATION.md)

## Replay

The source calculations reuse [the native coupled CAMBER transfer](https://github.com/Hubify-Projects/bigbounce/tree/97065ff7e42a8f08c188dd6340bcbb3dffda1e15/research/alp-linear-stress-20261206), [the matched ACT binning and score scripts](https://github.com/Hubify-Projects/bigbounce/tree/2069bedcbca71b927d2fd13303a6b199c89244a1/research/alp-act-polarization-20261206), and [the Planck release replay](https://github.com/Hubify-Projects/bigbounce/tree/a75753cc275909422828cda6e9c698cdd91670b8/research/alp-polarization-transfer-20261206). The current launch wrappers expect the Pro directory layout. The two draw 17751 input endpoint parameter vectors are recorded in the control transfer results.

    bash run-local.sh transfer_profiles.py nominate
    bash run-local.sh transfer_profiles.py reference
    bash run-local.sh transfer_profiles.py reference --refine
    bash run-local.sh transfer_profiles.py controls
    bash run-local.sh transfer_profiles.py controls --refine
    for mode in reference reference-refined controls controls-refined; do
        bash score-local.sh "$mode"
    done
    bash run-local.sh summarize.py summary.json --figure polarization-grid.png
    shasum -a 256 -c output.sha256

The archive serves the scored ACT bandpower templates and the Planck low-multipole spectra. They allow the released likelihood checks to be replayed without rerunning the Boltzmann transfer. The input release archives were verified against the existing exact SHA-256 digests. See the [method](METHOD.md) and the [numerical checks](CHECKS.md).

Codex ran the computations on the Pro CPU. A separate Codex/Astra reviewer checked the native rotation comparison, proposed the noiseless ACT shape test and independently recomputed the high-mass rotation lever arms and the scope of the score differences. No external compute was used.

[Follow-up at the fitted cosmologies](ENDPOINTS.md)
