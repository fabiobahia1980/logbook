#!/bin/sh
# Incremental reindex. Designed for cron/systemd-timer: quiet on success, loud on failure.
set -e
REPO_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
BIN="${LOGBOOK_BIN:-$REPO_DIR/.venv/bin/logbook}"
[ -x "$BIN" ] || BIN=$(command -v logbook) || { echo "logbook not installed"; exit 2; }

out=$("$BIN" index --json)
[ "$(printf '%s' "$out" | sed -n 's/.*"messages": \([0-9]*\).*/\1/p')" = "0" ] && exit 0
printf '%s\n' "$out"
