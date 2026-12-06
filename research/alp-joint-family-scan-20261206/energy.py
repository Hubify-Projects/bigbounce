"""Evaluate the spectator energy cap with the same pinned CAMBER background."""
import camb
import numpy as np
from scipy.optimize import brentq

from profile import CENTER, configure


def fitted_background(model, values):
    hubble = values[0]
    standard = camb.get_background(configure((None, 0.), values, 1., 1.25, 8050), no_thermo=True)

    def background(vacuum):
        params = configure(model, values, vacuum, 1.25, 8050)
        return camb.get_background(params, no_thermo=True)

    if model[0] in (None, 0.):
        return standard, standard, 1.
    vacuum = brentq(lambda fraction: background(fraction).hubble_parameter(0.) / hubble - 1.,
                    .9, 1., xtol=1e-11)
    return background(vacuum), standard, vacuum


def peak_fraction(model, values=CENTER, samples=16001):
    sky, standard, vacuum = fitted_background(model, values)
    scales = np.geomspace(1 / 3001, 1., samples)
    densities = sky.get_background_densities(scales, ["de", "tot"])
    de_zero = standard.get_background_densities(1., ["de"])["de"][0]
    scalar = densities["de"] / scales**4 - vacuum * de_zero
    if np.min(scalar) < -1e-10 * de_zero:
        raise ValueError("Computed scalar density is negative")
    scalar = np.maximum(scalar, 0.)
    total = densities["tot"] / scales**4
    if np.any(np.diff(total) > 0) or np.any(np.diff(scalar) > 1.e-8 * de_zero):
        raise ValueError("Endpoint-ratio bound requires monotone densities")
    return {
        "lower": float(np.max(scalar / total)),
        "upper": float(max(np.max(scalar[:-1] / total[1:]), scalar[-1] / total[-1])),
        "vacuum_fraction_of_dark_energy_today": float(vacuum),
    }
