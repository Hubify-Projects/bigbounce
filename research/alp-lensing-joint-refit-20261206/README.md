# BigBounce ALP draw 17751 with CMB lensing reconstruction in the fit

Adding ACT DR6 and Planck PR4 reconstruction to the fit reduced the score advantage of the selected ALP draw by 0.105 χ² for corrected Pantheon+ and 0.129 for DES-Dovekie. The fully refitted difference stayed below one χ² unit in both cases. The supernova term still contributed most of the ALP draw's relative improvement, while the primary CMB term favored flat ΛCDM.

![Paired score differences for corrected Pantheon+ and DES-Dovekie before and after fitting with the joint ACT and Planck reconstruction.](lensing-joint.png)

All differences are ALP minus flat ΛCDM. Lower scores indicate better fit.

| Supernova sample | Joint fit without reconstruction | Reconstruction term at those frozen points | Change attributable to refitting | Joint fit including reconstruction |
| --- | ---: | ---: | ---: | ---: |
| Corrected Pantheon+ | −0.612 | +0.287 | −0.182 | −0.508 |
| DES-Dovekie | −0.585 | +0.316 | −0.187 | −0.456 |

Refitting offsets part of the lensing penalty in both samples. It also changes the scores of the other probes. The final reconstruction term itself is +0.068 for corrected Pantheon+ and +0.059 for Dovekie. The three middle contributions in the table add to the last column subject to rounding. Details are in the [method](METHOD.md) and [per-probe results](summary.json).

All 16 search stages passed the convergence and trust-region checks. The higher-accuracy readback changed the paired differences by at most 0.025 χ², and perturbing both starts changed them by at most 0.025. Both readbacks preserve the sign and scale of the change on adding reconstruction. The higher-accuracy readback rescored each fitted point with native SRoll2 and reprofiled calibrations.

These comparisons hold the mass and initial angle of a post-selected ALP history fixed. They use an additive likelihood for primary spectra and reconstruction, with the released ACT–Planck covariance within the reconstruction block. The score differences quantify sensitivity for this draw under that covariance approximation. Model-family inference requires predefined mass and angle search limits or priors and selection calibration. The two supernova fits share the same CMB and BAO data.

## Replay and independent review

Use the compiled CAMBER build at `925b0960b86e721f37c8ad71cfb8915d29d0d148` and the released ACT reconstruction likelihood at `5d54308ec60acbf545fd4e46a10091cc6f8a2237`. Download `ACT_dr6_likelihood_v1.2.tgz` and verify its SHA-256 is `bbcde3bcacd7c9a97138c4873c8a1217635a18504d15c4f86b1fba39d3601085`. Pass the extracted `v1.2` directory. Use the CMB/BAO data and Python environment from the joint fit and the supernova input files from the corrected Pantheon+ and Dovekie runs. The two result files record the SHA-256 of the selected history file, starting points and supernova inputs. [CMB and BAO setup](https://github.com/Hubify-Projects/bigbounce/tree/99884fba3d8d56945607542025deffc21afb3a2f/research/alp-joint-cmb-bao-20261206) · [Corrected Pantheon+](https://github.com/Hubify-Projects/bigbounce/tree/88614ec00494e20326d86a563d41027096a4a936/research/alp-corrected-pantheon-20261206) · [Supernova refits](https://github.com/Hubify-Projects/bigbounce/tree/54b68f96cc8acd7213f007f994810c3655d50899/research/alp-supernova-refit-20261206) · [ACT data release](https://lambda.gsfc.nasa.gov/product/act/actadv_dr6_lensing_lh_get.html)

Set `PYTHONPATH` to the compiled CAMBER and the earlier CMB, BAO, supernova and reconstruction analysis modules, as shown in [the Pro launch wrapper](run-local.sh). Run both starts on the same inputs.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 joint_refit.py draws.npz corrected-fit.json refit-results.json packages corrected-data original-data v1.2 joint-results.json --workers 4
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 joint_refit.py draws.npz corrected-fit.json refit-results.json packages corrected-data original-data v1.2 alternate-results.json --workers 3 --alternate-start
    python3.12 compare.py joint-results.json alternate-results.json summary.json lensing-joint.png
    shasum -a 256 -c output.sha256

Codex ran the fits on the MacBook Pro CPU. A separate Codex/Astra reviewer checked whitening, calibration, identical fit dimensions, and the reconstruction convention. The signed-in Google Antigravity reviewer was Gemini 4 Hydrogen Extra High. It independently identified post-selection and primary/reconstruction cross-covariance as the limits on inference and suggested opening the ALP mass and initial angle in a joint profile. The reviewer had the method and no results. The actual alternate starts and accuracy readbacks, reported above, check numerical stability directly. The work used public released data and local compute.
