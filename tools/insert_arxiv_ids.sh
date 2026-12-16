#!/usr/bin/env bash
# The old automation edits a superseded P1A/P1B layout and prints unguarded
# Convex writes. Preserve the entry point so old callers get an explicit stop.
set -eu
cat >&2 <<'CHECKLIST'
Retired arXiv ID workflow. No files or registry records changed.
1. Confirm the current manuscript and companion list with the author.
2. Match public arXiv records to the exact cited manuscripts.
3. Update the active bibliography, rebuild the bundle and inspect the PDF.
4. Verify the approved parent version, PDF digest and page count before
   recording the release through the active registry.
CHECKLIST
case "${1:-}" in -h|--help) exit 0 ;; *) exit 2 ;; esac
