#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
start=$SECONDS
while (( SECONDS - start < 1200 )); do
  count=$(find profiles -name '*.json' | wc -l)
  if [[ "$count" -eq 46 ]]; then break; fi
  sleep 8
done
[[ "$count" -eq 46 ]] || { printf 'Only %s of 46 profiles completed\n' "$count" >&2; exit 2; }
archive=../alp-lensing-joint-refit/joint-results.json
bash run-local.sh summarize.py "$archive" first-pass-summary.json
top_nodes=()
while IFS= read -r tag; do top_nodes+=("$tag"); done < <(python3 - <<'PY'
import json
from pathlib import Path
for survey in json.loads(Path("first-pass-summary.json").read_text()):
    print(survey["best_sampled"]["tag"])
PY
)
[[ "${#top_nodes[@]}" -eq 2 ]]
bash run-local.sh scan.py --workers 2 --alternate "${top_nodes[@]}"
bash run-local.sh summarize.py "$archive" summary.json --require-alternate --figure family-scan.png
paths=()
for tag in "${top_nodes[@]}"; do
  paths+=("profiles/$tag.json" "alternate/$tag.json")
done
bash run-local.sh rotation_gate.py fitted-best-rotation.json --profiles "${paths[@]}"
