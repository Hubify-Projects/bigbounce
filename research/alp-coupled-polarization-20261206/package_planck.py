"""Preserve exactly the multipoles consumed by the LoLLiPoP replay."""
import argparse
import json
from pathlib import Path

import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode",choices=("full","precision","refitted"))
args = parser.parse_args()
root = Path(".")
label = "" if args.mode == "full" else "-"+args.mode
with np.load(root/args.mode/"spectra.npz") as a:
    np.savez_compressed(root/("planck-spectra"+label+".npz"),ids=a["ids"],
                        ell=a["ell"][:31],spectra=a["spectra"][:,:2,:31])
output = root/("planck"+label+".json")
if output.is_file():
    data = json.loads(output.read_text())
    data["scope"] = ("Both templates in each pair use the same native coupled background and perturbations. "
                     "Constant matched at the coupled recombination visibility peak. "
                     "Planck amplitude is profiled. Added detector angles are fixed stress cases. "
                     + ("H0 selected by the separate parity-even profile for each draw."
                        if args.mode=="refitted" else "H0 fixed at 67.36 for all draws."))
    output.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
