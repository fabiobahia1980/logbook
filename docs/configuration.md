# Configuration

Everything is environment variables plus one state directory. There is no daemon config, no
YAML schema to migrate.

| Variable | Default | Meaning |
|---|---|---|
| `MEM_HOME` | `~/.logbook` | all state: config, store, notes, watermark |
| `MEM_STORE` | `$MEM_HOME/store` | ChromaDB directory (override to share one store across homes) |
| `MEM_SOURCE_DB` | `~/.hermes/state.db` | SQLite transcript store to mine (read-only) |
| `MEM_PORT` | `7799` | sidecar port for `logbook serve` |

Set them in the shell that launches your agent, or in `$MEM_HOME/.env` if your launcher
supports it. Per-project logbooks are the common pattern:

```bash
MEM_HOME=~/logbooks/acme MEM_SOURCE_DB=~/acme/state.db logbook index
```

## `$MEM_HOME/config.json`

Written by `logbook init`; informational only (the env wins at runtime).

```json
{
  "version": "0.1.0",
  "created": "2026-12-10T22:10:00",
  "source_db": "/Users/you/.hermes/state.db",
  "store": "/Users/you/.logbook/store",
  "embedding": "all-MiniLM-L6-v2",
  "retrieval": "hybrid (vector + FTS5 BM25, RRF)"
}
```

## Scheduled indexing

Cron (quiet on success, exits non-zero on failure):

```cron
40 3 * * *  /path/to/logbook/bin/logbook-reindex.sh >> ~/.logbook/cron.log 2>&1
```

macOS launchd alternative — note that an agent running inside a supervised gateway may be
blocked from `launchctl bootstrap`; run it from a plain terminal:

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.you.logbook-reindex.plist
```

Sidecar, if you want one process to own both search and reindex:

```bash
logbook serve --port 7799      # POST /reindex is then available
```

## Retrieval tuning

| Knob | Where | Default | Effect |
|---|---|---|---|
| chunk size / overlap | `logbook/index.py` | 1200 / 200 | bigger = fewer, fatter hits |
| per-message cap | `logbook/index.py` | 6000 chars | stops one dump owning the space |
| fusion constant | `logbook/hybrid.py` | `RRF_K=60` | 60 is the standard; tune only with evidence |
| candidate pool | `logbook/hybrid.py` | `max(4k, 20)` | wider pool, better fusion, slower |
| stopwords | `logbook/hybrid.py` | EN+PT list | add your language |

## Changing the embedding model

The model is chosen in one place, `logbook/index.py:embed_batch()`. After changing it:

```bash
logbook index --rebuild
```

Vectors from different models do not compare. A partial re-embed produces confident nonsense —
always `--rebuild`, and re-run your known-answer queries afterwards.

## Health

```bash
logbook doctor     # exit 0 = usable; prints one line per problem otherwise
logbook status     # watermark, chunk count, note files
curl -s localhost:7799/health
```
