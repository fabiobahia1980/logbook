# MERGE PLAN — logbook absorbs local-recall (rev 3)

## 1. Engine merge (logbook canonical)
- `~/Projects/logbook/logbook/index.py` — logbook base; port local-recall chunking constants; collection `logbook`.
- `~/Projects/logbook/logbook/hybrid.py` — run `eval_cases.json` against both implementations; keep higher hybrid score (baseline 37/40); delete loser.
- `~/Projects/logbook/logbook/server.py` — logbook base + default port 7799; preserve exact HTTP contract (§2).
- `~/Projects/logbook/logbook/config.py` — `$MEM_*` env vars; defaults to `~/.hermes/logbook/`.
- `notes.py`, `cli.py` unchanged.

## 2. Wire-contract gate
- Enumerate old adapter calls: `grep -nE "requests\.(get|post)|url|json=|timeout" ~/.hermes/plugins/local-recall/__init__.py`.
- Enumerate sidecar routes: `grep -nE "@app\.(get|post)|route|def " ~/Projects/logbook/logbook/server.py`.
- New `~/Projects/logbook/tests/test_wire_contract.py` — fixtures for every endpoint/payload/status/timeout used by adapter; assert logbook server returns same shapes/errors. Gate: all pass before adapter rename. If divergence, update `server.py` to old contract.

## 3. Adapter packaging + lifecycle/env fix
- New `~/Projects/logbook/hermes_plugin/logbook/__init__.py` — copy `~/.hermes/plugins/local-recall/__init__.py`, rename; retain all 14 hooks.
- Spawn explicitly: `subprocess.Popen(["logbook","serve"], env=allowlist)` with `PATH`, `HOME`, `MEM_HOME=~/.hermes/logbook`, `MEM_STORE=~/.hermes/logbook/store`, `MEM_PORT=7799`, `MEM_SOURCE_DB=...`; strip `PYTHONPATH`, `VIRTUAL_ENV`, chromadb vars. This preserves the sanitised-env isolation boundary.
- Persist per-conversation prefetch/sync state to `~/.hermes/logbook/adapter_state.json` atomically on `queue_prefetch`, `sync_turn`, `on_session_end`; load in `initialize`; flush in `shutdown`. Fixes state loss on plugin reload/crash. (No evidence this Hermes build hot-swaps plugins; added defensively.)
- New `~/Projects/logbook/hermes_plugin/logbook/plugin.yaml` — `name: logbook`, port 7799.
- Install: `ln -s ~/Projects/logbook/hermes_plugin/logbook ~/.hermes/plugins/logbook`.
- New `~/Projects/logbook/tests/test_adapter_smoke.py` — fake contexts; each hook no exception/expected keys; reinstantiate adapter and assert state restored; assert spawned child env excludes chromadb and includes `MEM_*`; kill sidecar mid-turn and assert fail-open. Gate: pass.

## 4. Assets moved
- `~/.hermes/local-recall/eval.py` → `~/Projects/logbook/logbook/eval.py`; imports `logbook.*`.
- `~/.hermes/local-recall/eval_cases.json` → `~/Projects/logbook/logbook/eval_cases.json` (frozen, 40 cases).
- README score table → `~/Projects/logbook/README.md` § Benchmarks.

## 5. Data migration
- Rebuild, do not copy: `logbook init && logbook index` (~234s) into `~/.hermes/logbook/store`, collection `logbook`. Old 117 MB store untouched as rollback asset. Rationale: collection/schema drift makes copy unsafe.

## 6. Cutover order (each gated)
1. Build new store → gate: `logbook eval` hybrid ≥37/40, needle ≥15/20, session ≥15/20.
2. Wire contract + adapter smoke tests → gate: all pass.
3. `~/.hermes/config.yaml`: `memory.provider: logbook` → restart Hermes → gate: prefetch fires; kill sidecar mid-turn → recall fails open, turn completes.
4. `launchctl unload ~/Library/LaunchAgents/com.oibaf.local-recall.plist`; `launchctl load ~/Library/LaunchAgents/com.oibaf.logbook.plist` (KeepAlive, 7799) → gate: sidecar auto-respawns.
5. `~/.hermes/scripts/logbook-reindex.sh` daily 03:40 replaces `local-recall-reindex.sh`; remove old crontab line → gate: one reindex succeeds.
6. After 7 clean days: `rm -rf ~/.hermes/plugins/local-recall ~/.hermes/local-recall` (store last); delete old plist and cron script.

## 7. Rollback (valid until step 6)
Revert `config.yaml` provider to `local-recall`; `launchctl unload com.oibaf.logbook.plist && load com.oibaf.local-recall.plist`; restore old cron line. Old store/plugin/plist intact through step 5. Rollback <2 min.

## 8. Invariants
One store (`~/.hermes/logbook/store`), one sidecar (7799), one scheduler (launchd + one cron), one provider (`logbook`), one package (`pip -e ~/Projects/logbook`). Hermes venv never imports chromadb. Transcripts read-only. Recall fails open.