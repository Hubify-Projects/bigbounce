# Codex subscription runtime

## Purpose

The BigBounce runtime uses the installed Codex CLI with the user's ChatGPT
login for every OpenAI review/orchestration task. OpenAI API billing is
permanently disabled in active review dispatch. It does not use an Anthropic runtime,
and the Codex subscription leg explicitly removes `OPENAI_API_KEY`,
`CODEX_API_KEY`, and `ANTHROPIC_API_KEY` from its process environment so
authentication cannot silently switch to an API-key path.

Validated locally on 2026-07-14:

- `codex-cli 0.144.3`
- `codex login status` -> `Logged in using ChatGPT`
- locally exposed subscription model: `gpt-5.6-sol`
- `codex exec` supports `--sandbox`, `--ask-for-approval`, `--ephemeral`,
  `--ignore-user-config`, `--output-last-message`, `--cd`, `--model`, and `-c`

The default reasoning setting is `high`. An unsupported model or effort fails
that leg visibly; there is no silent model fallback.

## Controls

These contain no secrets and are shared by the INT, cron, and watchdog tools:

```bash
export BIGBOUNCE_CODEX_SUBSCRIPTION_ENABLED=1  # set 0 to disable immediately
export BIGBOUNCE_CODEX_MODEL=gpt-5.6-sol
export BIGBOUNCE_CODEX_EFFORT=high
export BIGBOUNCE_CODEX_BIN=/opt/homebrew/bin/codex  # optional
export BIGBOUNCE_WATCHDOG_CODEX_TIMEOUT_SECONDS=900
```

Accepted effort values are `minimal`, `low`, `medium`, `high`, `xhigh`, `max`,
and `ultra`; the selected model must support the chosen value. The local
`gpt-5.6-sol` catalog currently exposes `low`, `medium`, `high`, `xhigh`, `max`,
and `ultra`.

The reviewer legs and watchdog recovery are permanently `read-only`,
`approval=never`, and ephemeral. They cannot edit the repository, commit,
push, drive a browser, or write review/Convex/site state. Reviewer final text is
saved under the existing INT evidence directories with `codex` in its filename
and run-log keys (`codex=`, `codex_raw=`).

The durable cron tick is role-sensitive.

The driver lease is stored on `Hubify-Projects/bigbounce` main. The selected
Git remote must point to that repository for both fetch and push. In a fork
checkout, set `BIGBOUNCE_LEASE_REMOTE` to a configured canonical upstream
remote. A fork, different branch, or split fetch/push configuration cannot
acquire the driver role. Older installed launch scripts need to be updated
through the coordinated writer handoff before this check covers them.

- `lease-free`: fixed `read-only`; it reports one recommendation and cannot act.
- `driver`: retains the existing authorized mutation contract only after the
  remote lease is acquired. The default is `danger-full-access` because that
  contract includes repository edits, git commit/push, Convex/network access,
  and possibly the already-headed browser. This is intentionally not used for
  lease-free or watchdog work. `BIGBOUNCE_CRON_DRIVER_SANDBOX=workspace-write`
  may be tested on a machine where its network and git behavior is sufficient.

## No-launch validation

These commands verify resolution and ChatGPT authentication without creating
review output, acquiring a lease, writing a heartbeat, mutating Convex, or
starting an agent:

```bash
BIGBOUNCE_INT_WAVE_DRY_RUN=1 tools/int_wave.sh P1U
BIGBOUNCE_INT_WAVE_DRY_RUN=1 tools/int_wave_apjs.sh
BIGBOUNCE_CRON_DRY_RUN=1 tools/bigbounce_cron_tick.sh
BIGBOUNCE_CRON_ROLE_POLICY=auto BIGBOUNCE_REVIEW_GENERATION="${BIGBOUNCE_REVIEW_GENERATION:?use the original activation}" BIGBOUNCE_REVIEW_WRITE_SOURCE=supabase PAPER_VERSION_WRITE_SOURCE=supabase BIGBOUNCE_CRON_DRY_RUN=1 BIGBOUNCE_CRON_DRY_RUN_ROLE=driver tools/bigbounce_cron_tick.sh
BIGBOUNCE_WATCHDOG_DRY_RUN=1 tools/loop_watchdog.sh
```

Static validation:

```bash
bash -n tools/int_wave.sh tools/int_wave_apjs.sh \
  tools/bigbounce_cron_tick.sh tools/loop_watchdog.sh
shellcheck tools/int_wave.sh tools/int_wave_apjs.sh \
  tools/bigbounce_cron_tick.sh tools/loop_watchdog.sh
```

## Deployment

Render the templates in `tools/launchd` for the account that will own the
jobs. The following writes reviewable plists under `~/Code`. Run it from
the pinned BigBounce checkout.

```bash
python3 - <<'PYTHON'
from pathlib import Path
from xml.sax.saxutils import escape

code_root = Path.home() / "Code"
output = code_root / "bigbounce-runtime"
output.mkdir(exist_ok=True)
for template in sorted(Path("tools/launchd").glob("com.bigbounce.*.plist")):
    text = template.read_text().replace("__BIGBOUNCE_CODE_ROOT__", escape(str(code_root)))
    (output / template.name).write_text(text)
PYTHON
plutil -lint ~/Code/bigbounce-runtime/com.bigbounce.*.plist
```

The rendered jobs read scripts from `~/Code/bigbounce` and write logs and
state under `~/Code/bigbounce-runtime`. During a coordinated installation,
verify that the selected checkout is clean, at the pinned revision, and
readable by launchd. Inspect the installed job configurations on each machine
before replacing them.

The cron template starts in `BIGBOUNCE_CRON_ROLE_POLICY=lease-free` and skips
all lease operations. The lease helper records claims and releases in Git. Watchdog
alerts use local logs and optional macOS notifications. Neither helper posts
to Convex, even when invoked directly with old alert flags enabled. Keep the
zero values in both templates for compatibility with older scripts during
rollback. Direct calls default to read-only observation.
For `auto`, explicitly set both `BIGBOUNCE_REVIEW_WRITE_SOURCE` and
`PAPER_VERSION_WRITE_SOURCE` to the same active backend (`convex` or
`supabase`). Missing or conflicting values stop the tick before lease
acquisition. Matching settings do not establish database authority.
Supabase auto mode requires the original BIGBOUNCE_REVIEW_GENERATION
and byte-identical writer tools in the configured checkout. Refresh the
embedded SHA-256 pins only with a tested writer release. An adjacent
staging directory cannot satisfy this check. The tick starts a research
session. It neither enqueues nor delivers review jobs. Check live authority
separately and quarantine work from previous activations.
Only switch the designated machine to `auto` after its
canonical lease destination and active review-writer authority are verified.
Set that machine's `BIGBOUNCE_WATCHDOG_EXPECTED_ROLE` to `driver` in the same
maintenance window. The observer template watches its own hourly cron start.
Observer heartbeats and watchdog logs stay under the configured runtime
directory. Only the driver uses the checkout mirror.
Cron driver, cron observer and watchdog diagnostic heartbeats use separate
files. A fresh heartbeat records scheduler activity for the named role.
Research results and writer authority have their own checks.

The cron and watchdog wrappers now publish heartbeat JSON with temp-file plus
atomic-rename, preventing readers from observing the previous truncate/write
window.

### Verify the watchdog on macOS

Run `python3 tools/tests/test_watchdog_launchd.py` in a GUI login session.
The test loads unique, unscheduled jobs using a mock CLI and disables
notifications and Convex alerts. It leaves diagnostic files under `~/Code`.
A valid cron start needs a matching machine ID, role, source and timezone-aware
timestamp. A start alone cannot establish that the agent finished.

Keep the diagnostic in the foreground so launchd can supervise it. Login
has a 30-second timeout. The model command uses the configured positive
timeout in seconds without leading zeros. Both commands allow five seconds
for termination. If recovery fails, check the timestamp of the last good
diagnostic and the newest watchdog log entry. The one-hour cooldown starts
when the attempt is recorded. A successful diagnostic never refreshes cron.

### Public archive check

Run `tools/site_freshness_check.sh --report` from a complete checkout.
Provide the BigBounce project’s public `sb_publishable_` key through
`NEXT_PUBLIC_SUPABASE_ANON_KEY` or a single-line file at
`~/Code/bigbounce-runtime/publishable-key`. Keep the key out of Git.
Service keys and JWTs are rejected. Only the pinned public Supabase
project receives requests. Reinstall the updated pre-push hook together
with the helper when using this gate.

Exit 0 means the checked surfaces matched, 1 identifies stale content
and 2 means the checker could not establish freshness. A missing history,
ambiguous current version or incomplete response prevents a pass. Update
the explicit slug inventory when the public portfolio changes. Current
versions are selected by parsed date, then creation time. The linked local
PDF must match the winning record's historical MD5 consistency field.
This check does not authenticate the author or download a hosted file. The wave
date and version checks use sequential public reads. They cannot prove
transactional parity, writer authority or the existence of active runs.

## Rollback

1. Stop and disable the selected LaunchAgents and verify that their children
   drained before rolling back their runtime configuration.
2. Restore the previous reviewed job configuration and exact checkout
   revision. Keep writer mode closed during validation.
3. Verify templates with `plutil -lint` and use the no-state previews. A
   scheduled read-only smoke test verifies noninteractive credential access
   before the director enables the designated writer.
