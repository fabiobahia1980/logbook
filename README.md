# logbook

**Talk to one agent. It remembers everything.**

`logbook` is a **memory distro** for coding agents — the same shape as
[firstmate](https://github.com/kunchenguid/firstmate), pointed at memory instead of shipping:
the clone *is* the install. `AGENTS.md` is the contract, `.agents/skills/` are the procedures,
`bin/` is the tooling, `$MEM_HOME` is the only state. No service to host, no account, no
API key, no palace metaphor.

```
$ logbook recall "why did we drop the mempalace plugin"
[1] 2026-12-10 assistant · Review mempalace repos and draft action plan  (vector)
    session local-b3842b1f  msg 10696
    the 96.6% headline is ChromaDB's default MiniLM over verbatim text; the palace
    hierarchy regresses retrieval by 7.2pp...
```

## Why another memory system

Because the popular ones optimize the wrong layer. A memory store has exactly three jobs:

1. **Keep the original text.** Verbatim, not extracted, not paraphrased.
2. **Find it again.** Cheaply, locally, without an LLM in the loop.
3. **Separate what was mined from what was decided.**

`logbook` does those three and nothing else. It has no hierarchy of wings and rooms, no
compression dialect, no benchmark narrative. Measured on a real 8k-chunk agent corpus:

| Retrieval | hit@5 |
|---|---|
| vectors only, exact cosine (40-case set) | 60% (24/40) |
| keyword only, SQLite FTS5 (40-case set) | 88% |
| **hybrid, RRF-fused (94-case set)** | **84%** (79/94) |

A 40-case set said 93%; the wider 94-case set says **84%** (86% session, 82% needle). The
smaller number is the real one — the earlier figure was a sample artifact. What moves it is
measured in [`docs/retrieval-ablation.md`](docs/retrieval-ablation.md): chunk size, headers and
keyword-query width are each worth 0–3 points, so the remaining gap to 90% is the embedder.

The honest reading: keyword search gets you most of the way for free, vectors catch the
paraphrase keyword misses, and fusion beats either alone. A system claiming a much higher raw
number on a different corpus is telling you about its embedding model, not about your data.

## Quick start

```bash
git clone https://github.com/fabiobahia1980/logbook ~/logbook
cd ~/logbook
bash bin/logbook-bootstrap.sh          # venv + deps + doctor (silent-ish when ready)
```

Then launch any coding agent in that directory — it reads `AGENTS.md` and becomes the **keeper**:

```bash
claude      # or codex / grok / opencode / pi / your harness
```

Or drive it directly:

```bash
logbook init                     # $MEM_HOME, source db, config
logbook eval                     # frozen acceptance harness (session recall + needle)
logbook index                    # mine new turns + changed notes
logbook recall "flaky login test" -k 6
logbook remember "Port 7799 is the sidecar; 7788 was the adb bridge." --tag correction
logbook status
logbook doctor
logbook serve                    # optional localhost sidecar for tool-calling agents
```

## The contract in one screen

| Role | Does |
|---|---|
| **captain** (human) | states what must be remembered; approves promotions and deletions |
| **keeper** (agent) | mines the log, answers recall, writes durable notes, curates tiers |
| **sources** | transcripts, notes, repos — read-only, never edited |

Three laws: **verbatim first**, **disk is the truth**, **write what is durable, mine the rest**.
Full text in [`AGENTS.md`](AGENTS.md).

## Layout

```
AGENTS.md                  # the contract — read this first
.agents/skills/            # agent-loaded: recall, remember, sweep
bin/                       # bootstrap, reindex (cron-ready)
logbook/                   # the engine — the only implementation
  config.py                # $MEM_HOME / $MEM_SOURCE_DB
  index.py                 # transcript mining (incremental, read-only on the source)
  hybrid.py                # vectors + FTS5 BM25, RRF fusion
  notes.py                 # the write half
  server.py                # localhost sidecar
  eval.py + eval_cases.json# frozen acceptance harness (40 cases)
  cli.py                   # init/index/recall/remember/eval/serve/status/doctor/install-hermes
integration/hermes/        # the Hermes adapter (the only harness-specific file)
integration/launchd/       # KeepAlive unit for the sidecar
docs/                      # architecture, configuration, acceptance
```

## Hermes integration

```bash
logbook install-hermes     # symlink the adapter into ~/.hermes/plugins/logbook
hermes plugins enable logbook && hermes memory setup logbook
```

The adapter never imports chromadb — it talks to `logbook serve` on 127.0.0.1:7799, so
Hermes's managed venv stays untouched and a dead sidecar costs recall, never a turn.

## State

```
$MEM_HOME/
  config.json        index_state.json
  store/             ChromaDB (vectors + metadata)
  notes/YYYY-MM-DD.md
```

Set `MEM_HOME` for a per-project or per-machine logbook; `MEM_SOURCE_DB` to point at a
different SQLite transcript store. Defaults: `~/.logbook` and Hermes Agent's
`~/.hermes/state.db`.

## Scheduled reindex

```cron
40 3 * * *  /path/to/logbook/bin/logbook-reindex.sh >> ~/.logbook/cron.log 2>&1
```

Quiet on success (no new turns), loud on failure. `logbook serve` also exposes
`POST /reindex` if you prefer the sidecar to own it.

## What it is not

- Not a hosted service, not a SaaS, not multi-tenant.
- Not an extraction pipeline: it does not summarize your history into "facts".
- Not a palace. The structure is two tiers — mined and written — because that is what the
  retrieval actually needs.

## Lineage

The *distro* shape (clone = install, `AGENTS.md` contract, bundled skills, `bin/`, disk state)
is [firstmate](https://github.com/kunchenguid/firstmate)'s, applied to memory. The engine is the
one built and measured in this repo; the rejected alternative (MemPalace-style palaces with
benchmark-shaped claims) is documented in [`docs/architecture.md`](docs/architecture.md#why-not-a-palace).

MIT — Fabio Bahia.
