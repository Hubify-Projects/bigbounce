"""Compute native primary spectra, distances and corrected reconstruction bandpowers together."""
import camb
import numpy as np
from scipy.optimize import brentq

from act_dr6_lenslike import generic_lnlike, pp_to_kk
from profile import C_KMS, configure


def predict_joint(model, values, z, accuracy, lmax, lens_accuracy, lens_data):
    hubble = values[0]

    def hubble_error(vacuum):
        p = configure(model, values, vacuum, accuracy, lmax)
        return camb.get_background(p, no_thermo=True).hubble_parameter(0.) / hubble - 1.

    vacuum = 1. if model[0] in (None,0.) else brentq(hubble_error, .9, 1., xtol=1e-11)
    p = configure(model, values, vacuum, accuracy, lmax)
    p.set_for_lmax(lmax, lens_output_margin=1250, lens_potential_accuracy=lens_accuracy, nonlinear=True)
    p.NonLinearModel.set_params(halofit_version="mead2016")
    sky = camb.get_results(p)
    if abs(sky.hubble_parameter(0.) - hubble) >= 1e-6:
        raise ValueError("Flatness solve did not reproduce the trial Hubble rate")
    # Keep primary anisotropy output in the original pipeline's D_l convention.
    primary = sky.get_total_cls(lmax=lmax, CMB_unit="muK", raw_cl=False)[:, [0,3,1]]
    ell = np.arange(4001, dtype=float)
    pp = sky.get_lens_potential_cls(lmax=4000,raw_cl=True)[:,0]
    tt, ee, bb, te = sky.get_total_cls(lmax=4000,CMB_unit="muK",raw_cl=True).T
    kk = pp_to_kk(pp,ell)
    lens_score, lens_theory = generic_lnlike(
        lens_data,ell,kk,ell,tt,ee,te,bb,trim_lmax=2998,return_theory=True)
    return {
        "spectra":primary, "dm":(1+z)*sky.angular_diameter_distance(z),
        "dh":C_KMS/sky.hubble_parameter(z), "rdrag":float(sky.get_derived_params()["rdrag"]),
        "lens_score":float(-2*lens_score), "lens_theory":lens_theory,
    }
