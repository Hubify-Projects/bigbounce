#!/usr/bin/env bash
# post_verdict.sh — record one external verdict and recompute the paper's
# readiness cap from the EXT-reviewer formula.
#
#   1. externalReviews:upsertByLabelDate  (real verdict, raw-path in notes)
#   2. query the paper's externalReviews rows -> latest-per-EXT-reviewer
#   3. readiness = 50 + sum over {grok,chatgpt,gemini} of latest score
#          ACCEPT 16.7 / MINOR 12 / MAJOR 6 / REJECT 0  (per reviewer)
#   4. papers:setReadinessCap
#
# Usage:
#   tools/post_verdict.sh <paper> <reviewer-label> <recommendation> \
#                         <majorCount> <minorCount> <raw-path>
#     <paper>          P1U|P2|P3|P4|P5  (or any registered canonical paper slug)
#     <reviewer-label> free label, e.g. "H17H-Grok" (must contain grok|chatgpt|gemini)
#     <recommendation> accept|minor-revisions|major-revisions|reject|pending
#
# Proven-recipe source: ~/.claude/scistack/astrostack/bigbounce-r-round/SKILL.md

set -euo pipefail

CONVEX_MUT="https://brilliant-panther-471.convex.cloud/api/mutation"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

die() { echo "FAIL: $*" >&2; exit 1; }

slug_for_paper() {
  case "$1" in
    P1U) echo "paper-1a" ;;
    P2)  echo "paper-2" ;;
    P3)  echo "paper-3" ;;
    P4)  echo "paper-4" ;;
    P5)  echo "paper-5" ;;
    *)   if [[ "$1" =~ ^paper-[a-z0-9]+$ ]]; then printf '%s\n' "$1"; fi ;;
  esac
}

[ $# -eq 6 ] || die "usage: tools/post_verdict.sh <paper> <reviewer-label> <recommendation> <majorCount> <minorCount> <raw-path>"
PAPER="$1"; RLABEL="$2"; REC="$3"; MAJ="$4"; MIN="$5"; RAW="$6"

SLUG="$(slug_for_paper "$PAPER")"; [ -n "$SLUG" ] || die "unknown paper '$PAPER'"
case "$REC" in accept|minor-revisions|major-revisions|reject|pending) ;; *) die "bad recommendation '$REC'" ;; esac

TODAY_HUMAN="$(date '+%B %-d, %Y')"

# verbatim verdict line from the raw file (first line matching VERDICT), + path
VLINE=""
if [ -f "$RAW" ]; then
  VLINE="$(grep -iE 'VERDICT' "$RAW" | head -1 | tr -d '\r' || true)"
fi
NOTES="$(printf '%s | raw: %s' "${VLINE:-$REC}" "$RAW")"

case "${BIGBOUNCE_REVIEW_WRITE_SOURCE-}" in
  supabase)
    [ "${PAPER_VERSION_WRITE_SOURCE-supabase}" = supabase ] || die "conflicting publication authority"
    exec python3 "$SCRIPT_DIR/post_review_verdict.py" "$SLUG" "$RLABEL" "$TODAY_HUMAN" \
      "$(date '+%Y-%m-%d')" "$REC" "$MAJ" "$MIN" "$NOTES" "$RAW"
    ;;
  convex)
    [ "${PAPER_VERSION_WRITE_SOURCE-convex}" = convex ] || die "conflicting publication authority"
    ;;
  *) die "set BIGBOUNCE_REVIEW_WRITE_SOURCE explicitly to convex or supabase" ;;
esac

# Test the authorized read before the legacy writer can make a partial change.
python3 "$SCRIPT_DIR/convex_review_reader.py" score "$SLUG" --require-registered >/dev/null || die "operator review read unavailable"

# ---- step 1: upsert the review row ----
echo "=== post_verdict :: $SLUG / $RLABEL -> $REC (maj=$MAJ min=$MIN) ==="
UPSERT_PAYLOAD="$(python3 - "$SLUG" "$RLABEL" "$TODAY_HUMAN" "$MAJ" "$MIN" "$REC" "$NOTES" "$RAW" <<'PY'
import json, sys
slug, label, when, maj, minc, rec, notes, raw = sys.argv[1:9]
print(json.dumps({
  "path": "externalReviews:upsertByLabelDate",
  "args": {
    "paperSlug": slug,
    "source": "internal-stage3",
    "reviewerLabel": label,
    "receivedAt": when,
    "blockerCount": 0,
    "majorCount": float(maj),
    "minorCount": float(minc),
    "recommendation": rec,
    "notes": notes,
    "pdfUrl": raw,
  },
  "format": "json",
}))
PY
)"
UP_RESP="$(curl -sS -X POST "$CONVEX_MUT" -H 'Content-Type: application/json' -d "$UPSERT_PAYLOAD")"
echo "    upsert: $UP_RESP"
echo "$UP_RESP" | python3 -c 'import sys,json;sys.exit(0 if json.load(sys.stdin).get("status")=="success" else 1)' \
  || die "externalReviews upsert did not succeed"

# ---- step 2: query rows + compute latest-per-EXT-reviewer readiness ----
LIST_RESP="$(python3 "$SCRIPT_DIR/convex_review_reader.py" score "$SLUG")" \
  || die "review posted, but readiness calculation needs an operator retry"
CAP="$(printf '%s' "$LIST_RESP" | python3 "$SCRIPT_DIR/score_verdict_rows.py")"
echo "    computed readiness cap: $CAP"

# ---- step 3: setReadinessCap ----
CAP_PAYLOAD="$(python3 - "$SLUG" "$CAP" <<'PY'
import json,sys
print(json.dumps({"path":"papers:setReadinessCap","args":{"slug":sys.argv[1],"cap":int(sys.argv[2])},"format":"json"}))
PY
)"
CAP_RESP="$(curl -sS -X POST "$CONVEX_MUT" -H 'Content-Type: application/json' -d "$CAP_PAYLOAD")"
echo "    setReadinessCap: $CAP_RESP"
echo "$CAP_RESP" | python3 -c 'import sys,json;sys.exit(0 if json.load(sys.stdin).get("status")=="success" else 1)' \
  || die "papers:setReadinessCap did not succeed"

echo "PASS: $SLUG $RLABEL=$REC cap=$CAP"

# ---- step 4: mirror this verdict into readinessMetrics (trajectory chart + ETA) ----
# One row per (paper, wave). Reviewer + wave label derived from the reviewer-label.
# Keeps the /reviews Verdict-trajectory chart + the homepage Submission-ready ETA
# live on every harvest with no extra manual step. Non-fatal: a readinessMetrics
# failure must not fail the verdict post.
REVIEWER="Grok"
case "$(printf '%s' "$RLABEL" | tr 'A-Z' 'a-z')" in
  *chatgpt*|*gpt*) REVIEWER="ChatGPT" ;;
  *grok*)          REVIEWER="Grok" ;;
  *gemini*)        REVIEWER="Gemini" ;;
esac
# wave label = reviewer-label with the trailing reviewer token stripped,
# e.g. "H17H-Grok" -> "H17H". Falls back to the full label.
WAVE_LABEL="$(printf '%s' "$RLABEL" | sed -E 's/[-_]?(chatgpt|gpt|grok|gemini)$//I')"
[ -n "$WAVE_LABEL" ] || WAVE_LABEL="$RLABEL"
TODAY_ISO="$(date '+%Y-%m-%d')"

# BUG-2 ROOT FIX (2026-07-13): the recordWave mutation is a FULL patch — it
# replaces the whole row from its args. The auto-call below only knows ONE
# reviewer verdict and defaults genuinelyNew/streak/open counts to 0, so if a
# richer wave row already exists for this (paperSlug, waveLabel) — e.g. the
# M18 adjudication rows P2 streak=7 / P1U streak=8 with multi-reviewer verdicts
# — patching it clobbers verdicts + zeroes the streak, forcing a manual re-post.
# NON-DESTRUCTIVE GUARD: skip the auto record_wave whenever a row for this
# (paperSlug, waveLabel) already exists with a non-empty verdict list. The
# orchestrator's own record_wave.sh call (with the full audit outcome) remains
# the authoritative writer for the row; post_verdict only bootstraps a wave row
# that does not exist yet.
EXISTING_WAVE="$(python3 - "$SLUG" "$WAVE_LABEL" <<'PY' 2>/dev/null || echo "unknown"
import sys, json, urllib.request
slug, wave = sys.argv[1], sys.argv[2]
req=urllib.request.Request(
    "https://brilliant-panther-471.convex.cloud/api/query",
    data=json.dumps({"path":"readinessMetrics:listWaves","args":{},"format":"json"}).encode(),
    headers={"Content-Type":"application/json"})
try:
    d=json.load(urllib.request.urlopen(req, timeout=20))
except Exception:
    print("unknown"); sys.exit(0)
rows=d.get("value") or []
for r in rows:
    if r.get("paperSlug")==slug and r.get("waveLabel")==wave:
        # non-empty = has at least one recorded verdict
        print("nonempty" if (r.get("verdicts") or []) else "empty")
        sys.exit(0)
print("absent")
PY
)"

if [ "$EXISTING_WAVE" = "nonempty" ]; then
  echo "    readinessMetrics: wave row $SLUG/$WAVE_LABEL already has verdicts — NOT clobbering (BUG-2 guard)"
elif [ -x "$SCRIPT_DIR/record_wave.sh" ]; then
  # No existing non-empty row: safe to bootstrap. genuinelyNew/streak/open
  # default to 0 — the orchestrator posts a fuller row via record_wave.sh
  # directly when it knows the audit outcome.
  "$SCRIPT_DIR/record_wave.sh" "$PAPER" "$WAVE_LABEL" "$TODAY_ISO" 0 0 0 0 \
    "$REVIEWER:EXT:$REC" "auto from post_verdict.sh ($RLABEL); raw: $RAW" \
    || echo "WARN: readinessMetrics record_wave failed (non-fatal)" >&2
fi
