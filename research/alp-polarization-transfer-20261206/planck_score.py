"""Score the constant/evolving pairs in the public Planck PR4 low-ell likelihood."""
import argparse
import hashlib
import json
from pathlib import Path

import camb
import numpy as np
from planck_2020_lollipop import lowlEB
from scipy.optimize import minimize_scalar

# From the likelihood project's published test fixture.
FIXTURE = dict(H0=67.66, As=2.088434844099595e-9, ombh2=.02226,
               omch2=.1188, ns=.9680, tau=.0580)
MODES = ("ee", "bb", "eb")
ANGLE_STRESS_DEG = (-.10, 0., .10)

def calibration_rotate(matrix, degrees):
    c, s = np.cos(2*np.deg2rad(degrees)), np.sin(2*np.deg2rad(degrees))
    ee, bb, eb = matrix
    mixed = 2*c*s*eb
    return np.array([c*c*ee+s*s*bb-mixed, s*s*ee+c*c*bb+mixed, c*s*(ee-bb)+(c*c-s*s)*eb])

def validate(like):
    pars = camb.set_params(**FIXTURE, lmax=30, lens_potential_accuracy=1)
    matrix = camb.get_results(pars).get_cmb_power_spectra(pars, CMB_unit="muK", raw_cl=True)["total"]
    spectra = dict(ee=matrix[:, 1], bb=matrix[:, 2], eb=np.zeros(matrix.shape[0]))
    with_eb = -2*like.loglike(spectra, A_planck=.9996)
    without_eb = -2*like.loglike({k: spectra[k] for k in ("ee", "bb")}, A_planck=.9996)
    if abs(with_eb-101.33) >= 1 or abs(with_eb-without_eb) > 1e-10:
        raise RuntimeError((with_eb, without_eb))
    unrotated = np.stack([spectra[key] for key in MODES])
    errors = []
    for angle in (-.1, .1):
        pars.birefringence_angle = angle
        rotated = camb.get_results(pars).get_birefringence_cls(
            30, CMB_unit="muK", raw_cl=True, lensed=True
        )[:, [1, 2, 4]].T
        expected = calibration_rotate(unrotated[:, :31], angle)
        if not np.allclose(rotated, expected, rtol=1e-10, atol=1e-14):
            raise RuntimeError(f"Calibration angle convention failed at {angle} degrees")
        errors.append(float(np.max(abs(rotated-expected))))
    return float(with_eb), max(errors)

def score(like, spectra, angle):
    rotated = dict(zip(MODES, calibration_rotate(spectra, angle)))
    def with_prior(cal):
        return -2*like.loglike(rotated, A_planck=cal)+((cal-1)/.0025)**2
    p = minimize_scalar(with_prior, bounds=(.985,1.015), method="bounded", options={"xatol":1e-10})
    if not p.success or not np.isfinite(p.fun) or not .98501 < p.x < 1.01499:
        raise RuntimeError(p)
    return dict(score=float(p.fun), amplitude_calibration=float(p.x))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("planck_inputs", "prediction", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    like = lowlEB({}, packages_path=str(args.planck_inputs.resolve()))
    chi2_fixture, rotation_check = validate(like)
    with np.load(args.prediction) as archive:
        # CAMBER outputs D_ell in μK². LoLLiPoP expects raw C_ell, still in μK².
        pairs = archive["spectra"][:, :2, :31, :][:, :, :, [1, 2, 4]].transpose(0,1,3,2)
        ell = archive["ell"][:31]
        factor = np.zeros(len(ell), dtype=float)
        factor[2:] = 2*np.pi/(ell[2:]*(ell[2:]+1))
        pairs = pairs * factor
        records = []
        for draw_id, (constant, evolving) in zip(archive["ids"], pairs):
            angle_cases = []
            for angle in ANGLE_STRESS_DEG:
                c, e = score(like, constant, angle), score(like, evolving, angle)
                angle_cases.append(dict(angle_deg=angle, constant=c, evolving=e,
                                        evolving_minus_constant=e["score"]-c["score"]))
            records.append(dict(draw_id=int(draw_id), cases=angle_cases))
    data_hash = hashlib.sha256((args.planck_inputs/"planck_2020_lollipop.tar.gz").read_bytes()).hexdigest()
    args.output.write_text(json.dumps({
        "likelihood": "Planck PR4 LoLLiPoP EE+BB+EB, ell 2–30",
        "scope": "Fixed fiducial source cosmology, per-pair fixed recombination angle, profiled Planck amplitude with released prior. Instrument angle offsets are assumed stress cases.",
        "fixture_chi2": chi2_fixture,
        "fixture_published_chi2": 101.33,
        "max_signed_rotation_check_error_muK2": rotation_check,
        "data_archive_sha256": data_hash,
        "scores": records,
    }, indent=2, allow_nan=False)+"\n")

if __name__ == "__main__":
    main()
