#!/usr/bin/env bash
# Isolated regression test: all pushes target a temporary local bare remote.
set -euo pipefail

SOURCE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/lab-lease-test.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT HUP INT TERM

git init --bare -q "$TMP/remote.git"
git init -q -b main "$TMP/seed"
git -C "$TMP/seed" config user.name test
git -C "$TMP/seed" config user.email test@example.invalid
mkdir -p "$TMP/seed/tools" "$TMP/seed/ops/handoff" "$TMP/seed/project-context/cron-logs"
cp "$SOURCE_ROOT/tools/lab_lease.sh" "$TMP/seed/tools/lab_lease.sh"
cp "$SOURCE_ROOT/tools/bigbounce_cron_tick.sh" "$TMP/seed/tools/bigbounce_cron_tick.sh"
chmod +x "$TMP/seed/tools/lab_lease.sh" "$TMP/seed/tools/bigbounce_cron_tick.sh"
printf '%s\n' '{' '  "holder": "",' '  "claimedUTC": "",' \
  '  "expiresUTC": "2020-01-01T00:00:00Z",' '  "ttlMinutes": 0,' \
  '  "lastAction": "test seed",' '  "seq": 0' '}' > "$TMP/seed/ops/handoff/LEASE.json"
printf 'seed\n' > "$TMP/seed/README.md"
git -C "$TMP/seed" add .
git -C "$TMP/seed" commit -qm seed
git -C "$TMP/seed" remote add origin "$TMP/remote.git"
git -C "$TMP/seed" push -qu origin main
git --git-dir="$TMP/remote.git" symbolic-ref HEAD refs/heads/main

git clone -q "$TMP/remote.git" "$TMP/a"
git clone -q "$TMP/remote.git" "$TMP/b"
for repo in a b; do
  git -C "$TMP/$repo" config user.name test
  git -C "$TMP/$repo" config user.email test@example.invalid
done

# Expose a canonical remote to the lease helper while routing every network
# operation to the sandbox's bare repo. No test leaves the machine.
CANONICAL=https://github.com/Hubify-Projects/bigbounce.git
BIGBOUNCE_TEST_GIT="$(command -v git)"
export BIGBOUNCE_TEST_GIT
export BIGBOUNCE_TEST_REMOTE="$TMP/remote.git"
export BIGBOUNCE_TEST_CANONICAL="$CANONICAL"
export BIGBOUNCE_TEST_TRANSPORT_LOG="$TMP/transport.log"
mkdir "$TMP/bin"
cat > "$TMP/bin/git" <<'GIT_SHIM'
#!/usr/bin/env bash
case " $* " in
  *" fetch "*|*" push "*)
    printf '%s\n' transport >> "$BIGBOUNCE_TEST_TRANSPORT_LOG"
    # Only rewrite the explicitly pinned fixture URL.
    cd_arg="$2"
    remote=""
    for arg in "$@"; do
      if [[ "$remote" == "--" ]]; then remote="$arg"; break; fi
      if [[ "$arg" == "--" ]]; then remote="--"; fi
    done
    [ -n "$remote" ] && [ "$remote" != "--" ] || exit 83
    fetch_url=$("$BIGBOUNCE_TEST_GIT" -C "$cd_arg" remote get-url --all -- "$remote")
    push_url=$("$BIGBOUNCE_TEST_GIT" -C "$cd_arg" remote get-url --push --all -- "$remote")
    [ "$fetch_url" = "$BIGBOUNCE_TEST_CANONICAL" ] && [ "$push_url" = "$BIGBOUNCE_TEST_CANONICAL" ] || exit 83
    exec "$BIGBOUNCE_TEST_GIT" -c "url.$BIGBOUNCE_TEST_REMOTE.insteadOf=$BIGBOUNCE_TEST_CANONICAL" "$@"
    ;;
  *) exec "$BIGBOUNCE_TEST_GIT" "$@" ;;
esac
GIT_SHIM
chmod +x "$TMP/bin/git"
export PATH="$TMP/bin:$PATH"
for repo in a b; do
  git -C "$TMP/$repo" remote set-url origin "$CANONICAL"
done
unset BIGBOUNCE_LEASE_REMOTE BIGBOUNCE_LEASE_BRANCH

expect_exit() {
  local expected="$1" result=0
  shift
  "$@" >/dev/null 2>&1 || result=$?
  [ "$result" -eq "$expected" ]
}

# A fork, conflicting push destination, or alternate branch stops before I/O.
git -C "$TMP/a" remote add fork https://github.com/houstongolden/bigbounce.git
expect_exit 5 env BIGBOUNCE_LEASE_REMOTE=fork "$TMP/a/tools/lab_lease.sh" claim machine-a 15
git -C "$TMP/a" remote set-url --push origin https://github.com/houstongolden/bigbounce.git
expect_exit 5 "$TMP/a/tools/lab_lease.sh" claim machine-a 15
git -C "$TMP/a" config --unset remote.origin.pushurl
git -C "$TMP/a" remote set-url --add --push origin "$CANONICAL"
git -C "$TMP/a" remote set-url --add --push origin https://github.com/houstongolden/bigbounce.git
expect_exit 5 "$TMP/a/tools/lab_lease.sh" claim machine-a 15
git -C "$TMP/a" config --unset-all remote.origin.pushurl
expect_exit 5 env BIGBOUNCE_LEASE_BRANCH=another-lease "$TMP/a/tools/lab_lease.sh" claim machine-a 15
[ ! -e "$BIGBOUNCE_TEST_TRANSPORT_LOG" ]

# Dirty + staged user state must survive every lease operation byte-for-byte.
printf 'dirty\n' >> "$TMP/a/README.md"
printf 'staged\n' > "$TMP/a/staged.txt"
git -C "$TMP/a" add staged.txt
STATUS_BEFORE="$(git -C "$TMP/a" status --porcelain=v1 -uall)"
INDEX_BEFORE="$(git -C "$TMP/a" write-tree)"
HEAD_BEFORE="$(git -C "$TMP/a" rev-parse HEAD)"

# Trap curl even in the watchdog, which prepends system binaries to PATH.
export BIGBOUNCE_HTTP_LOG="$TMP/http.log" BASH_ENV="$TMP/trap-http"
echo 'curl() { echo "$0" >>"$BIGBOUNCE_HTTP_LOG"; return 99; }' >"$BASH_ENV"
bash -c 'curl test' || [ "$?" = 99 ]
[ -s "$BIGBOUNCE_HTTP_LOG" ]
: >"$BIGBOUNCE_HTTP_LOG"
unset BIGBOUNCE_LEASE_CONVEX_NOTE BIGBOUNCE_WATCHDOG_CONVEX_ALERTS
expect_exit 4 "$TMP/a/tools/lab_lease.sh" status

"$TMP/a/tools/lab_lease.sh" claim machine-a 15 >/dev/null
"$TMP/a/tools/lab_lease.sh" holds machine-a
git -C "$TMP/b" remote add upstream "$CANONICAL"
git -C "$TMP/b" remote set-url origin https://github.com/houstongolden/bigbounce.git
BIGBOUNCE_LEASE_REMOTE=upstream "$TMP/b/tools/lab_lease.sh" holds machine-a
git -C "$TMP/b" remote set-url origin "$CANONICAL"
expect_exit 1 "$TMP/b/tools/lab_lease.sh" holds machine-b
expect_exit 1 "$TMP/b/tools/lab_lease.sh" claim machine-b 15
"$TMP/a/tools/lab_lease.sh" renew machine-a 20 >/dev/null
expect_exit 2 "$TMP/a/tools/lab_lease.sh" claim 'bad id' 15
expect_exit 2 "$TMP/a/tools/lab_lease.sh" renew machine-a 999
BIGBOUNCE_LEASE_CONVEX_NOTE=1 "$TMP/a/tools/lab_lease.sh" release machine-a >/dev/null

# An old environment must never reactivate retired writes.
for flag in unset 0 1 invalid; do
  if [ "$flag" != unset ]; then export BIGBOUNCE_WATCHDOG_CONVEX_ALERTS="$flag"; fi
  runtime="$TMP/watch-$flag"
  mkdir -p "$runtime"
  date +%s >"$runtime/marker"
  for state in missing stale; do
    if [ "$state" = stale ]; then
      echo '{"source":"cron-tick","lastTickUTC":"2001-01-01T00:00:00Z","machineId":"fixture","role":"lease-free"}' >"$runtime/LOOP_OBSERVER_HEARTBEAT.json"
    fi
    BIGBOUNCE_WATCHDOG_EXPECTED_ROLE=lease-free BIGBOUNCE_MACHINE_ID=fixture \
      BIGBOUNCE_WATCHDOG_NOTIFY=0 BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED=0 \
      BIGBOUNCE_RUNTIME_DIR="$runtime" BIGBOUNCE_REPO="$TMP/a" \
      BIGBOUNCE_WATCHDOG_RECOVERY_MARKER="$runtime/marker" \
      bash "$SOURCE_ROOT/tools/loop_watchdog.sh"
  done
  grep -q 'heartbeat missing' "$runtime/LOOP_WATCHDOG_LOG.md"
  grep -q 'heartbeat stale' "$runtime/LOOP_WATCHDOG_LOG.md"
done
unset BIGBOUNCE_WATCHDOG_CONVEX_ALERTS

# Concurrent contenders: exactly one isolated CAS wins.
set +e
"$TMP/a/tools/lab_lease.sh" claim machine-a 15 >"$TMP/a.out" 2>&1 & pa=$!
"$TMP/b/tools/lab_lease.sh" claim machine-b 15 >"$TMP/b.out" 2>&1 & pb=$!
wait "$pa"; ra=$?
wait "$pb"; rb=$?
set -e
[ $(( (ra == 0) + (rb == 0) )) -eq 1 ]

[ "$(git -C "$TMP/a" status --porcelain=v1 -uall)" = "$STATUS_BEFORE" ]
[ "$(git -C "$TMP/a" write-tree)" = "$INDEX_BEFORE" ]
[ "$(git -C "$TMP/a" rev-parse HEAD)" = "$HEAD_BEFORE" ]

# Preview mode only reports the configured role. It never claims a lease or
# creates state, even when displaying the driver command.
unset BIGBOUNCE_REVIEW_WRITE_SOURCE PAPER_VERSION_WRITE_SOURCE BIGBOUNCE_CRON_ROLE_POLICY
cron_common=(env BIGBOUNCE_CRON_DRY_RUN=1 BIGBOUNCE_REPO="$TMP/a"
  BIGBOUNCE_CODEX_BIN="$TMP/no-codex" BIGBOUNCE_LOGDIR="$TMP/cron-logs"
  BIGBOUNCE_RUNTIME_DIR="$TMP/runtime" BIGBOUNCE_CRON_LOCK="$TMP/cron.lock")
transport_before="$(wc -l < "$BIGBOUNCE_TEST_TRANSPORT_LOG")"
lease_free_out="$("${cron_common[@]}" "$TMP/a/tools/bigbounce_cron_tick.sh")"
[[ "$lease_free_out" == *"role=lease-free"* && "$lease_free_out" == *"no_state=1"* ]]
auto_preview=("${cron_common[@]}" BIGBOUNCE_CRON_ROLE_POLICY=auto BIGBOUNCE_CRON_DRY_RUN_ROLE=driver)
cron="$TMP/a/tools/bigbounce_cron_tick.sh"
expect_exit 1 "${auto_preview[@]}" "$cron"
expect_exit 1 "${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase "$cron"
expect_exit 1 "${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=convex PAPER_VERSION_WRITE_SOURCE=supabase "$cron"
expect_exit 1 "${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase PAPER_VERSION_WRITE_SOURCE=convex "$cron"
expect_exit 1 "${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=invalid PAPER_VERSION_WRITE_SOURCE=invalid "$cron"
# The legacy checkout cannot safely drive Supabase, even with a valid generation.
for generation in "" 0 03 9223372036854775808 3; do
  expect_exit 1 "${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase PAPER_VERSION_WRITE_SOURCE=supabase BIGBOUNCE_REVIEW_GENERATION="$generation" "$cron"
done
driver_out="$("${auto_preview[@]}" BIGBOUNCE_REVIEW_WRITE_SOURCE=convex PAPER_VERSION_WRITE_SOURCE=convex "$cron")"
[[ "$driver_out" == *"role=driver"* && "$driver_out" == *"no_state=1"* ]]
expect_exit 1 "${cron_common[@]}" BIGBOUNCE_CRON_ROLE_POLICY=lease-free BIGBOUNCE_CRON_DRY_RUN_ROLE=driver "$TMP/a/tools/bigbounce_cron_tick.sh"
cat > "$TMP/fixture-codex" <<'SH'
#!/bin/bash
if [ "$1" = login ] && [ "$2" = status ]; then
  echo 'Logged in using ChatGPT'
  exit 0
fi
printf '%s\n' "$@" > "$BIGBOUNCE_TEST_CODEX_ARGS"
cat >/dev/null
SH
chmod +x "$TMP/fixture-codex"
export BIGBOUNCE_TEST_CODEX_ARGS="$TMP/codex-args"
mkdir -p "$TMP/a/project-context"
env BIGBOUNCE_REPO="$TMP/a" \
  BIGBOUNCE_CODEX_BIN="$TMP/fixture-codex" BIGBOUNCE_LOGDIR="$TMP/forced-logs" \
  BIGBOUNCE_RUNTIME_DIR="$TMP/forced-runtime" BIGBOUNCE_CRON_LOCK="$TMP/forced.lock" \
  "$TMP/a/tools/bigbounce_cron_tick.sh"
grep -Fx 'read-only' "$TMP/codex-args"
jq -e '.role == "lease-free"' "$TMP/forced-runtime/LOOP_OBSERVER_HEARTBEAT.json"
[ ! -e "$TMP/forced-runtime/LOOP_HEARTBEAT.json" ]
env BIGBOUNCE_WATCHDOG_EXPECTED_ROLE=lease-free BIGBOUNCE_WATCHDOG_CONVEX_ALERTS=0 \
  BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED=0 BIGBOUNCE_REPO="$TMP/a" \
  BIGBOUNCE_RUNTIME_DIR="$TMP/forced-runtime" bash "$SOURCE_ROOT/tools/loop_watchdog.sh"
grep -F 'PASS   lease-free heartbeat fresh' "$TMP/forced-runtime/LOOP_WATCHDOG_LOG.md"
[ ! -e "$TMP/a/project-context/LOOP_OBSERVER_HEARTBEAT.json" ]
[ ! -e "$TMP/a/project-context/LOOP_WATCHDOG_LOG.md" ]
[ "$(git -C "$TMP/a" status --porcelain=v1 -uall)" = "$STATUS_BEFORE" ]
[ "$(git -C "$TMP/a" write-tree)" = "$INDEX_BEFORE" ]
[ ! -e "$TMP/runtime" ] && [ ! -e "$TMP/cron-logs" ] && [ ! -e "$TMP/cron.lock" ]
[ "$(wc -l < "$BIGBOUNCE_TEST_TRANSPORT_LOG")" = "$transport_before" ]

# Test a transport failure after the target itself passed validation.
expect_exit 5 env BIGBOUNCE_TEST_REMOTE="$TMP/missing.git" "$TMP/a/tools/lab_lease.sh" holds machine-a
[ "$(wc -l < "$BIGBOUNCE_TEST_TRANSPORT_LOG")" -eq $((transport_before + 1)) ]

if [ -s "$BIGBOUNCE_HTTP_LOG" ]; then cat "$BIGBOUNCE_HTTP_LOG" >&2; exit 1; fi
echo "PASS: no HTTP writes, canonical lease routing, isolated CAS, no-state cron preview, and worktree/index invariance"
