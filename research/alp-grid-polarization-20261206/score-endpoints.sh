#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
start=$SECONDS
while (( SECONDS - start < 1200 )); do
  if python3 - <<'PY' 2>/dev/null
import json, zipfile
from pathlib import Path
coverage=json.loads(Path("endpoint-coverage.json").read_text())
assert not coverage["missing"]
assert coverage["profiled"]
for mode in ("endpoints","endpoints-refined"):
    assert len(json.loads((Path(mode)/"result.json").read_text())["records"])==len(coverage["profiled"])
    with zipfile.ZipFile(Path(mode)/"spectra.npz") as archive:
        assert archive.testzip() is None
PY
  then
    bash score-local.sh endpoints & first=$!
    bash score-local.sh endpoints-refined & second=$!
    first_result=0
    second_result=0
    wait "$first" || first_result=$?
    wait "$second" || second_result=$?
    if (( first_result || second_result )); then exit 6; fi
    bash run-local.sh summarize.py endpoint-summary.json --modes endpoints
    exit 0
  fi
  sleep 8
done
exit 7
