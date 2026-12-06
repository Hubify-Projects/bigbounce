# Host-mass-corrected Pantheon+ and BigBounce draw 17751

The corrected Pantheon+ magnitude vector moved the joint CMB+BAO+SN score difference between fixed ALP draw 17751 and flat ΛCDM from **−0.35 to −0.65**. Negative values indicate a lower χ² for this ALP fit. The corrected comparison has a +0.69 CMB contribution, −0.20 from BAO and −1.15 from supernovae. This is a small difference conditional on one previously selected history. [Original fits and likelihood inputs](https://github.com/Hubify-Projects/bigbounce/tree/54b68f96cc8acd7213f007f994810c3655d50899/research/alp-supernova-refit-20261206)

We pinned Hoyt's corrected table at commit `59ccc4bbee7764094840477f5fee7b00d44ed645`. The accompanying uncorrected table is byte-identical to the original used by BigBounce. The correction preserves row order, survey IDs and both redshifts, with three verified naming aliases. It changes 114 magnitudes in the full table, 113 in our 1,590-row fit sample. Both fits use the same released covariance, as specified by the correction authors. [Author's release](https://github.com/tjhoyt/panplus_CorrectedLowZ/tree/59ccc4bbee7764094840477f5fee7b00d44ed645)

At the original fixed CMB+BAO cosmologies the correction alone changes the paired supernova score from −0.959 to −1.246. The exact linear response with the magnitude offset projected out gives the same change, −0.287. With the corrected magnitudes in the joint fit, the paired total was −0.620 at solver accuracy 1.0, −0.651 at 1.25 and −0.655 at 1.45. The full fit uses the same six cosmological parameters, two CMB calibrations and one supernova offset per model as the original analysis. The corrected comparison used one optimizer start per model from the prior CMB+BAO fits.

## Replay

Use the linked refit archive and its pinned CAMBER, ACT/Planck and BAO inputs. In this directory, save the pinned author's original table as `data/author-original.dat`, the `Pantheon+SH0ES_HoytFixLowZbiasCorr.dat` table as `data/pantheon.dat` and the original Pantheon+ covariance as `data/pantheon.cov`. The evidence files record checksums and the full scores. The helper scripts expect adjacent local copies of the previous research archives.

    python3.12 check_inputs.py > corrected-source.json
    python3.12 magnitude_sensitivity.py > corrected-frozen.json
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 refit.py draws.npz joint-results.json packages data data corrected-fit.json --survey Pantheon+ --workers 2
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3.12 readback.py draws.npz corrected-fit.json packages data data corrected-high.json

Pro Codex ran on local CPU. The data are public and separate from Air's held-out DESI mock investigation. No RunPod credits were used.
