#!/bin/bash
set -eu
base="$HOME/Code/science-stewards"
export ALP_POLARIZATION_ROOT="$base"
export PYTHONPATH="$base/alp-polarization-transfer/CAMBER:$base/alp-linear-stress:$base/alp-coupled-polarization:$base/alp-cmb-parameter-profile:$base/act-cmb-radiation/act-lite"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec "$base/act-cmb-radiation/.venv/bin/python" "$@"
