#!/bin/sh
# logbook bootstrap — preflight and install, idempotent.
# Silent when ready; one line per problem otherwise (like firstmate's fm-bootstrap).
set -e
REPO_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$REPO_DIR"

fail=0
say() { printf '%s\n' "$*"; }

command -v python3 >/dev/null 2>&1 || { say "MISSING: python3"; fail=1; }
command -v git     >/dev/null 2>&1 || { say "MISSING: git"; fail=1; }

if [ ! -d .venv ]; then
  say "ACTION: creating .venv (python3 -m venv .venv)"
  python3 -m venv .venv
fi

./.venv/bin/python -c "import chromadb" 2>/dev/null || {
  say "ACTION: installing deps (pip install -e .)"
  ./.venv/bin/pip install -q -e .
}

echo "MEM_HOME=${MEM_HOME:-$HOME/.logbook}"
echo "MEM_SOURCE_DB=${MEM_SOURCE_DB:-$HOME/.hermes/state.db}"

./.venv/bin/logbook doctor || fail=1
[ "$fail" -eq 0 ] && say "READY" || say "NOT READY — fix the lines above"
exit "$fail"
