#!/bin/bash
set -euo pipefail
# Manual macOS login-session integration test. Invoke via bash from a
# checkout. Requires timeout/gtimeout. No recurring jobs are installed.
# All four checks use a mock CLI. No login, agent or lease is needed.
[[ $(uname -s) == Darwin && $EUID != 0 ]] || exit 2
tools=$(cd "$(dirname "$0")/.." && pwd)
umask 077
cd "$HOME/Code"
mkdir -p science-stewards/scheduler-checks
base=$(mktemp -d "$PWD/science-stewards/scheduler-checks/aircheck.XXXXXX")
cd "$base"
mkdir -p bigbounce/tools/launchd bigbounce-runtime
cp "$tools/bigbounce_cron_tick.sh" bigbounce/tools/
cp "$tools/launchd/com.bigbounce.cron-tick.plist" bigbounce/tools/launchd/
echo "probe=$base"
domain=gui/$(id -u)
mkdir bigbounce/project-context
cat > "$base/fixture" <<'MOCK'
#!/bin/bash
set -eu
if [[ "$*" = 'login status' ]]; then echo 'Logged in using ChatGPT';exit;fi
[[ " $* " == *" --sandbox read-only "* && " $* " == *" exec --ephemeral "* ]] || exit 51
grep -q 'LEASE-FREE MODE' || exit 52
echo 'observer fixture executed'
MOCK
chmod 700 "$base/fixture"
for mode in missing denied ready fixturetest; do
  label="com.bigbounce.probe.$(basename "$base").$mode"
  file="$base/$label.plist"
  mkdir "$mode"
  if [[ $mode == ready || $mode == fixturetest ]];then mkdir -m 700 "$mode/runtime";fi
  if [[ $mode == denied ]];then mkdir -m 500 "$mode/runtime";fi
  python3 - "$base" "$mode" "$label" "$file" <<'RENDER'
import plistlib, sys
from pathlib import Path
base, mode, label, output = sys.argv[1:]
job = plistlib.loads(Path('bigbounce/tools/launchd/com.bigbounce.cron-tick.plist').read_bytes())
job.pop('StartCalendarInterval')
job['Label'] = label
job['ProgramArguments'] = [v.replace('__BIGBOUNCE_CODE_ROOT__', base) for v in job['ProgramArguments']]
env = job['EnvironmentVariables']
for key, value in env.items():
    env[key] = value.replace('__BIGBOUNCE_CODE_ROOT__', base)
for key in ('StandardOutPath','StandardErrorPath'):
    job[key] = base + '/' + mode + '/runtime/' + Path(job[key]).name
if (job['ProgramArguments'] != ['/bin/bash',base+'/bigbounce/tools/bigbounce_cron_tick.sh']
    or env['BIGBOUNCE_CRON_ROLE_POLICY'] != 'lease-free'
    or env['BIGBOUNCE_REPO'] != base+'/bigbounce'
    or env['BIGBOUNCE_RUNTIME_DIR'] != base+'/bigbounce-runtime'
    or env['BIGBOUNCE_LOGDIR'] != base+'/bigbounce-runtime'
    or env['BIGBOUNCE_CRON_LOCK'] != base+'/bigbounce-runtime/cron.lock'
    or job.get('RunAtLoad') or job.get('KeepAlive') or 'StartInterval' in job):
    raise SystemExit('Unexpected template or observer policy')
Path(output).write_bytes(plistlib.dumps(job))
RENDER
  plutil -insert EnvironmentVariables.BIGBOUNCE_CODEX_BIN -string "$base/fixture" "$file"
  [[ "$(plutil -extract EnvironmentVariables.BIGBOUNCE_CODEX_BIN raw "$file")" == "$base/fixture" ]]
  if [[ $mode != fixturetest ]];then
    plutil -insert EnvironmentVariables.BIGBOUNCE_CRON_DRY_RUN -string 1 "$file"
  fi
  plutil -lint "$file"
  ! grep -q 'StartCalendarInterval' "$file" || exit 30
  service="$domain/$label"
  launchctl bootstrap "$domain" "$file"
  trap 'launchctl bootout "$service" || true' EXIT
  launchctl kickstart "$service"
  for ((i=0;i<60;i++));do
    snapshot=$(launchctl print "$service")
    if grep -Eq 'last exit code = [0-9]+' <<< "$snapshot"; then break;fi
    sleep 0.5
  done
  echo "$mode"
  awk '/^\t(state|runs|last exit code) = /{print}' <<< "$snapshot"
  launchctl bootout "$service"
  trap - EXIT
  if launchctl print "$service" >/dev/null 2>&1;then exit 31;fi
  echo 'transient job removed'
  if [[ $mode == denied ]];then want=78;else want=0;fi
  grep -Eq "last exit code = $want($|:)" <<< "$snapshot" || exit 41
done
r=ready/runtime
if grep -q 'role=lease-free .*sandbox=read-only .*no_state=1' "$r/cron.out";then echo 'observer dry-run passed';else echo 'observer dry-run absent';exit 42;fi
test ! -e bigbounce-runtime/cron.lock.pid

test -z "$(ls -A bigbounce/project-context)"
test ! -e bigbounce-runtime/LOOP_HEARTBEAT.json
test ! -e bigbounce-runtime/cron.lock
grep -q 'observer fixture executed' bigbounce-runtime/tick-*.log
grep -q 'tick exit 0 role=lease-free' bigbounce-runtime/tick-*.log
grep -q 'lease-free' bigbounce-runtime/LOOP_OBSERVER_HEARTBEAT.json
echo 'mock observer passed under launchd, no checkout heartbeat, no driver heartbeat, lock released'
