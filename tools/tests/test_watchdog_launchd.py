"""Manual macOS integration test. Run with python3, signed into a GUI session.
Use disposable unscheduled jobs. No API, real model, notifications or lease.
"""
import datetime as dt
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import time

if not __debug__ or os.getuid() == 0:
    raise SystemExit("Run as the logged-in user with assertions enabled")
tools = Path(__file__).resolve().parents[1]
root = Path(tempfile.mkdtemp(prefix="watchdog-test.", dir=Path.home()/"Code"))
repo = root/"bigbounce"
(repo/"tools").mkdir(parents=True)
checkout = repo/"project-context"
checkout.mkdir()
runtime = root/"bigbounce-runtime"
runtime.mkdir()
script = repo/"tools/loop_watchdog.sh"
script.write_bytes((tools/script.name).read_bytes())
cli = root/"mock"
cli.write_text("""#!/bin/bash
set -eu
if [[ "$*" == "login status" ]]; then echo 'Logged in using ChatGPT'; exit; fi
[[ " $* " == *" --sandbox read-only "* && " $* " == *" exec --ephemeral "* ]]
grep -q 'LEASE-FREE'
echo attempt >> "$BIGBOUNCE_RUNTIME_DIR/attempts"
sleep 1
test ! -f "$BIGBOUNCE_RUNTIME_DIR/fail"
""")
cli.chmod(0o700)
domain = f"gui/{os.getuid()}"
template = tools/"launchd/com.bigbounce.loopwatchdog.plist"
job = plistlib.loads(template.read_bytes())
job.pop("StartInterval")
job["RunAtLoad"] = False
job["Label"] = "com.bigbounce." + root.name
service = domain + "/" + job["Label"]
for key in ("WorkingDirectory", "StandardOutPath", "StandardErrorPath"):
    job[key] = job[key].replace("__BIGBOUNCE_CODE_ROOT__", str(root))
job["ProgramArguments"] = ["/bin/bash", str(script)]
env = job["EnvironmentVariables"]
for k, v in env.items():
    env[k] = v.replace("__BIGBOUNCE_CODE_ROOT__", str(root))
assert env["BIGBOUNCE_WATCHDOG_CONVEX_ALERTS"] == "0"
assert env["BIGBOUNCE_WATCHDOG_EXPECTED_ROLE"] == "lease-free"
assert env["BIGBOUNCE_RUNTIME_DIR"] == str(runtime)
assert env["BIGBOUNCE_REPO"] == str(repo)
env.update(BIGBOUNCE_CODEX_BIN=str(cli), BIGBOUNCE_MACHINE_ID="here",
           BIGBOUNCE_WATCHDOG_NOTIFY="0")
plist = root/"test.plist"
plist.write_bytes(plistlib.dumps(job))
log = runtime/"LOOP_WATCHDOG_LOG.md"
recovery = runtime/"LOOP_WATCHDOG_HEARTBEAT.json"
observer = runtime/"LOOP_OBSERVER_HEARTBEAT.json"
marker = Path(env["BIGBOUNCE_WATCHDOG_RECOVERY_MARKER"])
assert marker.parent == runtime
attempts = runtime/"attempts"

def launch(*args):
    subprocess.run(["launchctl", *args], check=True)

def one():
    launch("bootstrap", domain, str(plist))
    try:
        launch("kickstart", service)
        for _ in range(180):
            snapshot = subprocess.check_output(["launchctl","print",service], text=True)
            if "last exit code = 0\n" in snapshot and "state = not running" in snapshot:
                break
            time.sleep(.5)
        else:
            raise RuntimeError("job did not exit cleanly")
    finally:
        launch("bootout", service)
    assert not list(checkout.iterdir())
    assert not (runtime/"LOOP_HEARTBEAT.json").exists()
    print(log.read_text().splitlines()[-1], flush=True)

print(root, flush=True)
one()
assert json.loads(recovery.read_text())["source"] == "watchdog-recovery"
assert not observer.exists()
assert "RECOVERY completed" in log.read_text()
assert attempts.read_text().splitlines() == ["attempt"]
# A diagnostic is never a cron start. Honor cooldown even if still down.
one()
assert "skipped" in log.read_text().splitlines()[-1]
assert attempts.read_text().splitlines() == ["attempt"]
# An unsuccessful diagnostic must leave the last good receipt untouched.
old = recovery.read_bytes()
marker.unlink()
(runtime/"fail").touch()
now = dt.datetime.now(dt.timezone.utc)
def record(age=0, **changes):
    data = dict(source="cron-tick", role="lease-free", machineId="here",
                lastTickUTC=(now-dt.timedelta(seconds=age)).isoformat())
    data.update(changes)
    observer.write_text(json.dumps(data))
record(4800)
one()
assert "stale" in log.read_text().splitlines()[-1]
assert "failed" in log.read_text().splitlines()[-1]
assert recovery.read_bytes() == old
for bad in [dict(machineId="other"),dict(source="watchdog-recovery"),
            dict(role="driver"),dict(age=-3600),dict(lastTickUTC="invalid"),
            dict(lastTickUTC=now.replace(tzinfo=None).isoformat())]:
    record(**bad)
    one()
    assert "missing/unparseable" in log.read_text().splitlines()[-2]
record(30)
one()
assert "PASS   lease-free heartbeat fresh" in log.read_text().splitlines()[-1]
assert attempts.read_text().splitlines() == ["attempt","attempt"]
print("PASS watchdog launchd cases")
