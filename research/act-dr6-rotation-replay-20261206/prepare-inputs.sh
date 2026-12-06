#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [ "$#" -ne 1 ]; then
  printf '%s\n' 'Usage: bash prepare-inputs.sh /absolute/path/to/pinned/python' >&2
  exit 2
fi
python="$1"
expected="$(cat act-only.sha)"
if [ ! -d act_dr6_analysis/.git ]; then
  git init -q act_dr6_analysis
  git -C act_dr6_analysis fetch -q --depth=1 https://github.com/pdp79/act_dr6_analysis.git "$expected"
  git -C act_dr6_analysis switch --detach --quiet FETCH_HEAD
fi
test "$(git -C act_dr6_analysis rev-parse HEAD)" = "$expected"
git -C act_dr6_analysis -c core.filemode=false diff --quiet HEAD --
mkdir -p input
base=https://lambda.gsfc.nasa.gov/data/act/pspipe
download() {
  file="$1"
  url="$2"
  if [ ! -f "$file" ]; then
    curl -fLsS --retry 2 --connect-timeout 15 --max-time 1200 "$url" -o "$file.partial"
    mv "$file.partial" "$file"
  fi
}
download input/dr6_data.tar.gz "$base/sacc_files/dr6_data.tar.gz"
download input/best-fits.tar.gz "$base/best_fits/act_dr6.02_best_fits_dr6_lcdm.tar.gz"
download input/binning_20 "$base/binning/binning_20"
download input/binning_50 "$base/binning/binning_50"
shasum -a 256 -c inputs.sha256
src=act_dr6_analysis
mkdir -p "$src/dr6_data/binning" "$src/dr6_data/best_fits" "$src/dr6_data/sacc_files" "$src/priors" "$src/results"
cp input/binning_20 input/binning_50 "$src/dr6_data/binning/"
tar -xzf input/best-fits.tar.gz -C "$src/dr6_data/best_fits" dr6_lcdm_best_fits/cmb.dat
tar -xzf input/dr6_data.tar.gz -C "$src/dr6_data/sacc_files" v1.0/dr6_data.fits
"$python" -S "$src/priors.py" "$src/priors"
