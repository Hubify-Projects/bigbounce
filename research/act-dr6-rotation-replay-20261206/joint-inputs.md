# Data custody for the joint ACT–Planck replay

The joint reproduction code was acquired at commit
615f899464e937282ed35e4556ebff35ac500dcc. Its Git tree and release list have
no generated likelihood archives or posterior chains. The frozen source
expects an official ACT auto-block SACC file and builds the joint
observed/theory spectra, mask-coupling and covariance products. The same
ACT maps participate in the ACT-only and joint analyses, so their fitted
angles should not be combined as independent evidence.

| Input | Evidence and status |
| --- | --- |
| ACT DR6 full SACC, fiducial CMB spectra and bin edges | NASA LAMBDA downloads acquired and hashed for the ACT-only replay. |
| ACT standard/source-free time splits, PSpipe windows and jitter-corrected beams | Cataloged by NASA LAMBDA. The joint run still needs a pinned manifest of exact file sizes and hashes. |
| Planck NPIPE A/B maps, their cross-beams and analysis masks | Identified in the author's instructions. Joint replay requires acquiring and verifying these inputs. |
| ACT filter point-source mask and ACT×ACT, ACT×Planck transfer matrices and TE corrections | Input filenames and layouts identified in the source. The author points to NERSC or Globus. The public NERSC web directory showed only the chains folder. The checked public URLs for the filter directories returned 404. No such missing input was replaced with an identity. |

The cheapest joint test is to obtain the exact published likelihood inputs
or to inventory and generate them. First reproduce the published fit under
its stated priors. Then run the same spectra through targeted calibration
and foreground variations. A model fit for a time-dependent axion rotation
also needs the polarization transfer response before the model can replace
the constant-angle template.

- [Pinned joint-analysis data instructions](https://github.com/LilleJohs/cosmic-birefringence-planck-act/blob/615f899464e937282ed35e4556ebff35ac500dcc/README.md)
- [NASA LAMBDA ACT products](https://lambda.gsfc.nasa.gov/product/act/act_dr6.02/)
- [NERSC public release index](https://portal.nersc.gov/project/act/dr6.02/)
