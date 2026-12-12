#!/usr/bin/env bash
set -euo pipefail
DIR="${BB_LOCAL_DIR:-$HOME/Code/.bigbounce-local/pg}"
export PATH="/opt/homebrew/bin:$PATH"
[ -f "$DIR/postgrest.pid" ] && kill "$(cat "$DIR/postgrest.pid")" 2>/dev/null || true
pg_ctl -D "$DIR/data" stop -m fast 2>/dev/null || true
echo "stopped (data kept in $DIR; rm -rf it to reset)"
