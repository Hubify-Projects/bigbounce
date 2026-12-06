#!/bin/bash
set -e
base="$HOME/Code/science-stewards"
export PYTHONPATH="$base/alp-lensing-prediction/act:$base/alp-polarization-transfer/CAMBER:$base/act-cmb-radiation/act-lite:$base/alp-linear-stress:$base/alp-coupled-polarization:$base/alp-cmb-parameter-profile:$base/alp-supernova-prediction:$base/alp-supernova-refit"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec "$base/act-cmb-radiation/.venv/bin/python" joint_refit.py "$base/alp-linear-stress/draws.npz" "$base/alp-corrected-pantheon/corrected-fit.json" "$base/alp-supernova-refit/results.json" "$base/act-cmb-radiation/packages" "$base/alp-corrected-pantheon/data" "$base/alp-supernova-refit/data" "$base/alp-lensing-prediction/likelihood-data/v1.2" "$@"
