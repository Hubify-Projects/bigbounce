#!/bin/bash
set -eu
base="$HOME/Code/science-stewards"
export PYTHONPATH="$base/alp-lensing-joint-refit:$base/alp-lensing-prediction/act:$base/alp-polarization-transfer/CAMBER:$base/act-cmb-radiation/act-lite:$base/alp-linear-stress:$base/alp-coupled-polarization:$base/alp-cmb-parameter-profile:$base/alp-supernova-prediction:$base/alp-supernova-refit"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export ALP_FAMILY_INPUTS="$base"
exec "$base/act-cmb-radiation/.venv/bin/python" "$@"
