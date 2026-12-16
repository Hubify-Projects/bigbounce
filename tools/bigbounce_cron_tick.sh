#!/usr/bin/env bash
# bigbounce_cron_tick.sh — canonical durable loop tick source.
#
# See tools/CODEX_SUBSCRIPTION_RUNTIME.md for the launchd templates.
#
# The lease is checked before work starts. One machine becomes DRIVER and may
# adjudicate/write verdicts or use the headed browser. Every other machine runs
# a read-only observer. The lease helper never touches this
# checkout's worktree or index.

set -uo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$HOME/Library/TinyTeX/bin/universal-darwin:$PATH"
REPO="${BIGBOUNCE_REPO:-$HOME/Code/bigbounce}"
LOGDIR="${BIGBOUNCE_LOGDIR:-$REPO/project-context/cron-logs}"
RUNTIME_DIR="${BIGBOUNCE_RUNTIME_DIR:-$HOME/Library/Application Support/bigbounce}"
ROLE_POLICY="${BIGBOUNCE_CRON_ROLE_POLICY:-lease-free}"
LOCK="${BIGBOUNCE_CRON_LOCK:-/tmp/bigbounce-cron.lock}"
CODEX_ENABLED="${BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED:-1}"
CODEX_BIN="${BIGBOUNCE_CODEX_BIN:-$(command -v codex 2>/dev/null || { [ -x /opt/homebrew/bin/codex ] && printf '%s' /opt/homebrew/bin/codex; })}"
# BIGBOUNCE_CRON_MODEL remains a compatibility alias; new deployments should
# use the shared BIGBOUNCE_CODEX_MODEL / BIGBOUNCE_CODEX_EFFORT knobs.
MODEL="${BIGBOUNCE_CODEX_MODEL:-${BIGBOUNCE_CRON_MODEL:-gpt-5.6-sol}}"
EFFORT="${BIGBOUNCE_CODEX_EFFORT:-${BIGBOUNCE_CRON_EFFORT:-high}}"
DRIVER_SANDBOX="${BIGBOUNCE_CRON_DRIVER_SANDBOX:-danger-full-access}"
LEASE_TTL="${BIGBOUNCE_LEASE_TTL_MINUTES:-75}"
MACHINE_ID="${BIGBOUNCE_MACHINE_ID:-$(hostname -s 2>/dev/null | tr -d '\n' | tr -c 'A-Za-z0-9._-' '-')}"
TS="$(date +%Y%m%d-%H%M%S)"

case "$ROLE_POLICY" in auto|lease-free) ;; *) echo "FAIL: BIGBOUNCE_CRON_ROLE_POLICY must be auto or lease-free" >&2; exit 1 ;; esac
# Reject ambiguous writer routing before login, lock, lease or heartbeat.
if [ "$ROLE_POLICY" = auto ]; then
  case "${BIGBOUNCE_REVIEW_WRITE_SOURCE-}:${PAPER_VERSION_WRITE_SOURCE-}" in
    convex:convex) ;;
    supabase:supabase)
      # Verify the actual checkout before any lease. Pins from publication candidate 30ce8f6c20.
      python3 -I -B - "$REPO" <<'PYTHON' || exit 1
import hashlib, os, re, sys
from pathlib import Path
generation = os.environ.get("BIGBOUNCE_REVIEW_GENERATION", "")
if not re.fullmatch("[1-9][0-9]{0,18}", generation) or int(generation) >= 2**63:
    sys.exit("FAIL: missing or invalid review generation")
tools = Path(sys.argv[1]) / "tools"
if tools.is_symlink():
    sys.exit("FAIL: unexpected writer tools symlink")
pins = {
    "review_job.py": "0b45cbd53a5889a0e2681cd1831634280580fc5a0c5d5b24aa4a11cb5516e650",
    "supabase_review_client.py": "b9eb5f4619337322714dc861ab1809f1147b2cea3810864712e755817992c3dd",
    "post_review_verdict.py": "9e5f627e00b7d1ef75979f48783c1c08578e2d991265097d5f6797876ec0a55a",
    "post_review_wave.py": "8371279bd9a720069a26ce02ce006eccd5d34d0a2a0549b80e9c58c637980fcb",
    "post_rigor_event.py": "d6d8475ca2c2229a18692bdc64364dd5ddc98fa03ef9c495afe9d16048b67e8e",
    "post_verdict.sh": "ecbbe2d5bdf684aa63455679a7a2c3ab0d8b4c29bdfc3430b23dc315c135265f",
    "record_wave.sh": "62eeeeb587e2b4089447509979a1e1534dc5ab876f59e1e16229ec05837a9160",
    "seed_external_reviews.mjs": "555dcf6a54f8c19cd1be169a7414716329923069ca55b27f7409f35df79627ec",
    "seed_external_reviews_supabase.py": "8b84bdabca7398e771b0195e13e327491197de46a1143c9cc8c7db7983bdac84",
    "directive_g.sh": "dbe52818b3720ae1110b2c4d7aa8f332aa275543f7854923d4171c4c753d1463",
}
for name, expected in pins.items():
    path = tools / name
    if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        sys.exit("FAIL: missing or unverified review client " + name)
PYTHON
      ;;
    *) echo "FAIL: auto requires explicit matching review and version sources" >&2; exit 1 ;;
  esac
fi
case "$CODEX_ENABLED" in 0|1) ;; *) echo "FAIL: BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED must be 0 or 1" >&2; exit 1 ;; esac
case "$EFFORT" in minimal|low|medium|high|xhigh|max|ultra) ;; *) echo "FAIL: BIGBOUNCE_CODEX_EFFORT must be minimal|low|medium|high|xhigh|max|ultra" >&2; exit 1 ;; esac
case "$DRIVER_SANDBOX" in workspace-write|danger-full-access) ;; *) echo "FAIL: BIGBOUNCE_CRON_DRIVER_SANDBOX must be workspace-write or danger-full-access" >&2; exit 1 ;; esac

# True no-launch/no-state validation path. It intentionally runs before mkdir,
# mutex, remote lease CAS, and heartbeat writes. Set DRY_RUN_ROLE=driver to
# inspect the authorized driver command; lease-free is the safe default.
if [ "${BIGBOUNCE_CRON_DRY_RUN:-0}" = "1" ]; then
  DRY_ROLE="${BIGBOUNCE_CRON_DRY_RUN_ROLE:-lease-free}"
  if [ "$ROLE_POLICY" = lease-free ] && [ "$DRY_ROLE" = driver ]; then
    echo "FAIL: lease-free configuration forbids previewing a driver command" >&2
    exit 1
  fi
  case "$DRY_ROLE" in driver) DRY_SANDBOX="$DRIVER_SANDBOX" ;; lease-free) DRY_SANDBOX="read-only" ;; *) echo "FAIL: BIGBOUNCE_CRON_DRY_RUN_ROLE must be driver or lease-free" >&2; exit 1 ;; esac
  LOGIN="unavailable"
  if [ -n "$CODEX_BIN" ]; then LOGIN="$(env -u OPENAI_API_KEY -u CODEX_API_KEY -u ANTHROPIC_API_KEY "$CODEX_BIN" login status 2>&1 || true)"; fi
  printf 'DRY_RUN role=%s codex_enabled=%s model=%s effort=%s sandbox=%s auth=%s no_state=1\n' \
    "$DRY_ROLE" "$CODEX_ENABLED" "$MODEL" "$EFFORT" "$DRY_SANDBOX" "$LOGIN"
  exit 0
fi

# Fail before mutex/lease/heartbeat state if the subscription runtime is
# disabled or unavailable. Never acquire the driver lease without an agent that
# can actually perform the tick.
if [ "$CODEX_ENABLED" = 0 ]; then
  echo "Codex subscription tick disabled by BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED=0" >&2
  exit 0
fi
[ -n "$CODEX_BIN" ] || { echo "codex CLI unavailable" >&2; exit 1; }
CODEX_LOGIN="$(env -u OPENAI_API_KEY -u CODEX_API_KEY -u ANTHROPIC_API_KEY "$CODEX_BIN" login status 2>&1 || true)"
printf '%s' "$CODEX_LOGIN" | grep -q 'Logged in using ChatGPT' || { echo "Codex ChatGPT login unavailable: $CODEX_LOGIN" >&2; exit 1; }
TIMEOUT_BIN="$(command -v timeout 2>/dev/null || command -v gtimeout 2>/dev/null || true)"
[ -n "$TIMEOUT_BIN" ] || { echo "timeout/gtimeout unavailable" >&2; exit 1; }

mkdir -p "$LOGDIR" "$RUNTIME_DIR"
LOG="$LOGDIR/tick-$TS.log"
# STICKY HEADED (2026-07-13, permanent): every browse relaunch this tick spawns
# must come back HEADED, not the server-node headless default. The EXT tools
# (ext_submit/ext_harvest/wave_submit) each re-export this, but exporting it at
# the cron root is belt-and-suspenders so any agent-spawned browse inherits it.
export BROWSE_HEADED=1

atomic_write() {
  local path="$1" body="$2" dir tmp
  dir="$(dirname "$path")"
  tmp="$(mktemp "$dir/.heartbeat.XXXXXX")" || return 1
  if ! printf '%s\n' "$body" > "$tmp"; then rm -f "$tmp"; return 1; fi
  chmod 0644 "$tmp" 2>/dev/null || true
  mv -f "$tmp" "$path"
}

# A local mutex prevents two launchd ticks on this machine from overlapping.
if [ -d "$LOCK" ]; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +55 2>/dev/null)" ]; then
    echo "[$TS] stale local lock (pid $(cat "$LOCK.pid" 2>/dev/null)) — reclaiming" >> "$LOGDIR/skips.log"
    rm -rf "$LOCK" "$LOCK.pid" 2>/dev/null
  else
    echo "[$TS] previous local tick still running (pid $(cat "$LOCK.pid" 2>/dev/null)) — skipping" >> "$LOGDIR/skips.log"
    exit 0
  fi
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "[$TS] local lock race — skipping" >> "$LOGDIR/skips.log"
  exit 0
fi
echo $$ > "$LOCK.pid"
trap 'rm -rf "$LOCK" "$LOCK.pid" 2>/dev/null' EXIT HUP INT TERM

cd "$REPO" || { echo "[$TS] cannot cd $REPO" >> "$LOG"; exit 1; }
LEASE="$REPO/tools/lab_lease.sh"

# Remote lease CAS. A network/parse failure fails closed into LEASE-FREE mode.
ROLE="lease-free"
LEASE_NOTE="lease unavailable or held by another machine"
if [ "$ROLE_POLICY" = lease-free ]; then
  LEASE_NOTE="configured lease-free"
elif "$LEASE" holds "$MACHINE_ID" >/dev/null 2>&1; then
  if "$LEASE" renew "$MACHINE_ID" "$LEASE_TTL" >> "$LOG" 2>&1; then
    ROLE="driver"; LEASE_NOTE="fresh lease renewed"
  fi
elif "$LEASE" claim "$MACHINE_ID" "$LEASE_TTL" >> "$LOG" 2>&1; then
  ROLE="driver"; LEASE_NOTE="lease claimed"
fi

# Heartbeat records machine identity and whether this tick owns the driver lane.
HEARTBEAT_NAME="LOOP_HEARTBEAT.json"
if [ "$ROLE" = lease-free ]; then
  HEARTBEAT_NAME="LOOP_OBSERVER_HEARTBEAT.json"
fi
HEARTBEAT_RUNTIME="$RUNTIME_DIR/$HEARTBEAT_NAME"
HEARTBEAT_REPO="$REPO/project-context/$HEARTBEAT_NAME"
HB_JSON="$(python3 - "$MACHINE_ID" "$ROLE" "$LEASE_NOTE" <<'PY'
import datetime, json, sys
print(json.dumps({
  "lastTickUTC": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
  "source": "cron-tick",
  "machineId": sys.argv[1],
  "role": sys.argv[2],
  "note": sys.argv[3] + "; Codex ChatGPT-subscription tick",
}))
PY
)"
atomic_write "$HEARTBEAT_RUNTIME" "$HB_JSON" 2>/dev/null || true
if [ "$ROLE" = driver ]; then
  atomic_write "$HEARTBEAT_REPO" "$HB_JSON" 2>/dev/null || true
fi

if [ "$ROLE" = "driver" ]; then
  ROLE_PROMPT="DRIVER MODE: machine $MACHINE_ID holds the fresh lab lease. Configured review and version source: $BIGBOUNCE_REVIEW_WRITE_SOURCE. Verify live authority and the current lease before any write. Stop on mismatch, closed or unknown authority. Never switch backends on failure. Use only the authorized review and version workflows. Do not publish papers or spend funds. Drive EXT only if the visible gstack browser is already healthy and reports Mode: headed; never substitute headless. Renew the lease before any additional long driver phase."
else
  ROLE_PROMPT="LEASE-FREE MODE: machine $MACHINE_ID does NOT hold the driver lease. This Codex run is READ-ONLY. Do not drive any browser, launch reviews or compute, adjudicate findings, edit files, write verdict/ledger/Convex/review state, or commit/push anything. Inspect current status and report exactly one bounded recommended next action for the lease holder. Re-check the lease next tick."
fi

PROMPT="Bigbounce durable loop tick. Repo: $REPO.

$ROLE_PROMPT

Read ops/RUNBOOK.md, CLAUDE.md directives I and J-M, and canonical SSOT first. Perform ONE atomic, idempotent increment in the allowed role. Never fake ACCEPT, fabricate science, or record a verdict without complete raw text and screenshot. Verify PDF provenance and reconcile the site and research record with the active registry. The legacy directive-G mirror is Convex-only. Report exactly what advanced and stop."

if [ "$ROLE" = "driver" ]; then
  SANDBOX="$DRIVER_SANDBOX"
else
  SANDBOX="read-only"
fi

printf '%s\n' "$PROMPT" | env -u OPENAI_API_KEY -u CODEX_API_KEY -u ANTHROPIC_API_KEY \
  "$TIMEOUT_BIN" 3000 "$CODEX_BIN" --cd "$REPO" --sandbox "$SANDBOX" \
    --ask-for-approval never --model "$MODEL" \
    -c "model_reasoning_effort=\"$EFFORT\"" exec --ephemeral --color never - \
    >> "$LOG" 2>&1
rc=$?
echo "[$TS] tick exit $rc role=$ROLE machineId=$MACHINE_ID model=$MODEL effort=$EFFORT sandbox=$SANDBOX auth=ChatGPT" >> "$LOG"

ls -t "$LOGDIR"/tick-*.log 2>/dev/null | tail -n +61 | xargs rm -f 2>/dev/null
exit "$rc"
