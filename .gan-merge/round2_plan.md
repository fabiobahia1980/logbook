# MERGE PLAN — logbook absorbs local-recall (rev 2)

## 1. Engine merge (logbook canonical)
- `~/Projects/logbook/logbook/index.py` — logbook base; port local-recall chunking constants and collection-name handling. Collection becomes `logbook`.
- `~/Projects/logbook/logbook/hybrid.py` — **decidable after eval port**: run `eval_cases.json` against both implementations; keep higher hybrid score (baseline 37/40). Loser deleted.
- `~/Projects/logbook/logbook/server.py` — logbook base + local-recall sanitised-env sidecar spawn + default port 7799. **Must preserve exact HTTP contract** (see §2).
- `~/Projects/logbook/logbook/config.py` — `$MEM_*` env vars; defaults to `~/.hermes/logbook/` so CLI works with no env.
- `~/Projects/logbook/logbook/notes.py`, `cli.py` — unchanged.

## 2. Wire-contract gate (fixes critique)
- Enumerate old adapter calls: `grep -nE "requests\.(get|post)|url|json=|timeout" ~/.hermes/plugins/local-recall/__init__.py`.
- Enumerate sidecar routes: `grep -nE "@app\.(get|post)|route|def " ~/Projects/logbook/logbook/server.py`.
- New `~/Projects/logbook/tests/test_wire_contract.py` — fixtures for every endpoint/payload/status code used by the adapter; asserts logbook server returns same shapes, timeouts, and error codes. **Gate: all pass before adapter rename.**
- If divergence: update `server.py` to match old contract, not the adapter.

## 3. Adapter packaging (prefetch stays inline)
- New `~/Projects/logbook/hermes_plugin/logbook/__init__.py` — copy of `~/.hermes/plugins/local-recall/__init__.py`, renamed; all 14 hooks retained. **Do not extract `prefetch.py`**; `queue_prefetch`, `sync_turn`, `on_session_end` per-conversation state remains in adapter. Spawns `logbook serve`.
- New `~/Projects/logbook/hermes_plugin/logbook/plugin.yaml` — `name: logbook`, port 7799.
- Install: `ln -s ~/Projects/logbook/hermes_plugin/logbook ~/.hermes/plugins/logbook`.
- New `~/Projects/logbook/tests/test_adapter_smoke.py` — calls each hook with fake Hermes context; asserts no exception and expected keys. Gate: pass.

## 4. Assets moved
- `~/.hermes/local-recall/eval.py` → `~/Projects/logbook/logbook/eval.py`; rewrite imports to `logbook.*`.
- `~/.hermes/local-recall/eval_cases.json` → `~/Projects/logbook/logbook/eval_cases.json` (frozen, 40 cases).
- README score table → `~/Projects/logbook/README.md` § Benchmarks.

## 5. Data migration
- **Rebuild, do not copy.** New store `$MEM_HOME/store` (`~/.hermes/logbook/store`), collection `logbook`. Run `logbook init && logbook index` (~234s). Rationale: collection/schema drift makes 117 MB copy unsafe; rebuild deterministic.
- Old store `~/.hermes/local-recall/store` untouched (rollback asset).

## 6. Cutover order (each gated)
1. Build new store → **gate**: `logbook eval` hybrid ≥37/40, needle ≥15/20, session ≥15/20.
2. Wire contract + adapter smoke tests → **gate**: all pass.
3. `~/.hermes/config.yaml`: `memory.provider: logbook` → restart Hermes → **gate**: prefetch fires; kill sidecar mid-turn → recall fails open, turn completes.
4. `launchctl unload ~/Library/LaunchAgents/com.oibaf.local-recall.plist`; `launchctl load ~/Library/LaunchAgents/com.oibaf.logbook.plist` (KeepAlive, 7799) → **gate**: sidecar auto-respawns.
5. `~/.hermes/scripts/logbook-reindex.sh` (daily 03:40) replaces `local-recall-reindex.sh`; remove old crontab line → **gate**: one reindex succeeds.
6. After 7 clean days: `rm -rf ~/.hermes/plugins/local-recall ~/.hermes/local-recall` (store last); delete old plist and cron script.

## 7. Rollback (valid until step 6)
Revert `config.yaml` provider to `local-recall`; `launchctl unload com.oibaf.logbook.plist && load com.oibaf.local-recall.plist`; restore old cron line. Old store, plugin, plist intact through step 5. Rollback <2 min.

## 8. Invariants
One store (`$MEM_HOME/store`), one sidecar (7799), one scheduler (launchd + one cron), one provider (`logbook`), one package (`pip -e ~/Projects/logbook`). Hermes venv never imports chromadb. Transcripts read-only. Recall fails open.