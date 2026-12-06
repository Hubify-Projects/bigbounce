"""Test whether the scored CAMBER lenses recover ΛCDM at zero ALP amplitude."""
import argparse
import json
from pathlib import Path

import numpy as np

from predict_lensing import COORD, TRIM_LMAX, VARIANT, build_spectra, generic_lnlike, load_data

p = argparse.ArgumentParser(description=__doc__)
for name in ("draws","joint","data","output"):
    p.add_argument(name,type=Path)
a = p.parse_args()
row = next(r for r in json.loads(a.joint.read_text())["results"] if r["draw_id"] is None)
values = [row["fit_parameters"][key] for key in COORD]
with np.load(a.draws) as d:
    i = int(np.flatnonzero(d["ids"] == 17751).item())
    mass = 10**float(d["log_mass"][i])
data = load_data(VARIANT,ddir=str(a.data),lens_only=False,like_corrections=True,
                 nsims_act=792.,nsims_planck=400.,trim_lmax=TRIM_LMAX)
outputs = []
for model in ((None,0.), (0.,mass)):
    ell, kk, tt, ee, te, bb, _ = build_spectra(model,values,1.,4000,4,True)
    ll, bands = generic_lnlike(data,ell,kk,ell,tt,ee,te,bb,trim_lmax=TRIM_LMAX,return_theory=True)
    outputs.append((float(-2*ll),bands))
control,zero = outputs
dscore = abs(zero[0]-control[0])
dband = float(np.max(np.abs(zero[1]/control[1]-1)))
if dscore > 1e-4 or dband > 1e-5:
    raise ValueError("Zero-amplitude CAMBER lensing does not recover the ΛCDM prediction")
a.output.write_text(json.dumps({"lcdm_chi2":control[0],"zero_amplitude_chi2":zero[0],
    "absolute_chi2_difference":dscore,"max_fractional_bandpower_difference":dband},indent=2)+"\n")
