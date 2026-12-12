# MERGE PLAN — logbook absorbs local-recall

## 1. Engine merge (logbook canonical)
- `~/Projects/logbook/logbook/index.py` — logbook base; port any local-recall-only helpers (chunking params, collection name constant).
- `~/Projects/logbook/logbook/hybrid.py` — **decidable**: run `eval_cases.json` against both files; keep the higher hybrid score (37/40 baseline). Discard loser.
- `~/Projects/logbook/logbook/server.py` — logbook base + local-recall's sanitised-env sidecar spawn + default port 7799.
- `~/Projects/logbook/logbook/config.py` — logbook `$MEM_*` env vars; add defaults resolving to `~/.hermes/logbook/` so CLI works with no env.
- `~/Projects/logbook/logbook/notes.py`, `cli.py` — unchanged (logbook-only features preserved).

## 2. Assets moved into logbook
- `~/.hermes/local-recall/eval.py` → `~/Projects/logbook/logbook/eval.py`
- `~/.hermes/local-recall/eval_cases.json` → `~/Projects/logbook/logbook/eval_cases.json` (frozen, 40 cases, never edited)
- Prefetch cache logic from plugin `__init__.py` → `~/Projects/logbook/logbook/prefetch.py` (imported by adapter)
- README score table → `~/Projects/logbook/README.md` § Benchmarks (vector 29/40, fts 35/40, hybrid 37/40, needle 15/20, session 15/20)

## 3. Adapter packaging
- New: `~/Projects/logbook/hermes_plugin/logbook/__init__.py` (from `~/.hermes/plugins/local-recall/__init__.py`, renamed; all 14 hooks retained; spawns `logbook serve` instead of `python server.py`).
- New: `~/Projects/logbook/hermes_plugin/logbook/plugin.yaml` — `name: logbook`, port 7799.
- Install: `ln -s ~/Projects/logbook/hermes_plugin/logbook ~/.hermes/plugins/logbook`.

## 4. Data migration
- **Rebuild, do not copy.** New store `$MEM_HOME/store`, collection `logbook`. Run `logbook init && logbook index` (~234s). Rationale: collection-name/schema drift makes 117 MB copy unsafe; rebuild is deterministic.
- Old store `~/.hermes/local-recall/store` left untouched (rollback asset).

## 5. Cutover order (each step gated)
1. Build new store → **gate**: `logbook eval` hybrid ≥37/40, needle ≥15/20, session ≥15/20.
2. `~/.hermes/config.yaml`: `memory.provider: logbook` → restart Hermes → **gate**: prefetch fires; kill sidecar mid-turn → recall fails open, turn completes.
3. `launchctl unload ~/Library/LaunchAgents/com.oibaf.local-recall.plist`; `launchctl load ~/Library/LaunchAgents/com.oibaf.logbook.plist` (KeepAlive, 7799) → **gate**: sidecar auto-respawns.
4. `~/.hermes/scripts/logbook-reindex.sh` (daily 03:40) replaces `local-recall-reindex.sh`; remove old crontab line → **gate**: one reindex run succeeds.
5. After 7 clean days: `rm -rf ~/.hermes/plugins/local-recall ~/.hermes/local-recall` (store last), delete old plist and cron script.

## 6. Rollback (valid until step 5)
Revert `config.yaml` provider to `local-recall`; `launchctl unload com.oibaf.logbook.plist && load com.oibaf.local-recall.plist`; restore old cron line. Old store, plugin, and plist remain intact through step 4. Rollback time <2 min, no data loss.

## 7. Invariants
One store (`$MEM_HOME/store`), one sidecar (7799), one scheduler (launchd + one cron), one provider (`logbook`), one package (`pip -e ~/Projects/logbook`). Hermes venv never imports chromadb. Transcripts read-only.