#!/bin/bash
set -eu
base="$HOME/Code/science-stewards"
lane="$base/alp-grid-polarization"
act="$base/act-planck-likelihood-replay"
transfer="$base/alp-polarization-transfer"
cd "$lane"
mode="$1"
python="$base/act-cmb-radiation/.venv/bin/python"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$act/replay-deps:$act:$base/act-calibration-sensitivity:$base/alp-act-polarization"
"$python" -S "$base/alp-act-polarization/bin_templates.py" "$mode/spectra.npz" "$mode/result.json" "$mode/act-templates.npz"
"$python" -S "$base/alp-act-polarization/score.py" "$mode/act-templates.npz" "$mode/act.json"
"$python" -S act_shape.py "$mode/act-templates.npz" "$mode/act-shape.json"
export PYTHONPATH="$transfer/CAMBER:$transfer/lollipop-site"
"$python" "$transfer/planck_score.py" "$transfer/planck-input" "$mode/spectra.npz" "$mode/planck.json"
