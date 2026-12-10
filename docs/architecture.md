# Architecture

```
$MEM_SOURCE_DB (transcripts, read-only)          $MEM_HOME/notes/*.md (written)
        │                                                  │
        ├── chunk (1200 chars, 200 overlap) ────────────────┤
        │                                                  │
        └──────────────► embedding (MiniLM, 384-d) ◄────────┘
                                  │
                          ChromaDB collection ($MEM_HOME/store)
                                  │
             ┌────────────────────┴────────────────────┐
        vector search                        SQLite FTS5 BM25
             └────────────────────┬────────────────────┘
                        RRF fusion (k=60) → top-k
                                  │
                    CLI · sidecar · agent tool
```

## The pipeline, and why each step is shaped that way

**1. Mine, never rewrite.** The source store is opened with `?mode=ro`. The indexer keeps a
`last_msg_id` watermark and processes only rows above it. History is append-only by
construction; a "correction" is a new written note, not an edit.

**2. Chunk with a header.** Each chunk is `[date] role · session: title\n<body>`. The header
gives the embedding context it would otherwise lack (a bare code fragment has no date and no
owner) and it is what the CLI shows back.

**3. Cap per-message text (6000 chars).** One 200 KB tool dump should not own a quarter of the
vector space. The first 6000 characters carry the signal; the rest is usually repetition.

**4. Skip the noise rows.** In Hermes-shaped stores: `active=0` duplicates, `[PRIOR CONTEXT`
compaction dumps, injected prompt boilerplate. Those are generic, huge, and they win top-K
against real content. Filtering them is worth more than any reranking model.

**5. Index tool rows, not just chat.** Most assistant turns in agent transcripts are
`content=''` tool-call shells; the substance is in `role='tool'` rows. Indexing only
user+assistant undercounts by ~6x.

**6. Hybrid retrieval.** Vectors find paraphrase; BM25 finds `main.py:112`, port numbers, error
strings, ids. Fusing with RRF (score = Σ 1/(60+rank)) needs no tuning, no model, no key, and
beats either alone on the measured corpus (93% vs 72% / 88% hit@5).

**7. Notes are a first-class source.** `logbook remember` appends markdown; the indexer picks it
up keyed by a notes fingerprint. This is the "written" tier and it outranks mined memory in
practice, because a note exists precisely when someone decided something.

## Why not a palace

The rejected design (MemPalace-style) organizes memories into wings → rooms → closets →
drawers and calls the hierarchy architecture. Measured on its own published reproduction, that
hierarchy *costs* 7.2 percentage points of retrieval recall versus plain verbatim vectors, and
its AAAK compression costs 12.4. Structure that does not improve retrieval is a taxonomy
wearing a hat.

What the structure *was* good for — scoping a search to one project — is one metadata filter
(`where={"session": …}`), which this engine has.

## Tiers

| Tier | Store | Lifecycle |
|---|---|---|
| working | session context | dies with the session |
| mined | `store/` | incremental forever; never auto-deleted |
| written | `notes/` | append-only; superseded by correction notes |
| durable | the agent's own budgeted memory | curated, captain-approved (see `sweep`) |

The keeper may move memory **up** one tier only with the captain's authority; it may never
delete a tier.

## Extension points

- **Sources** — anything SQLite with `messages(id, session_id, role, content, timestamp,
  tool_name)` and `sessions(id, title)` works today via `MEM_SOURCE_DB`. New formats belong in
  `logbook/sources/<name>.py` plus a config key; keep the chunker and retrieval untouched.
- **Embeddings** — `logbook/index.py` is the only place the model is chosen. Changing it means
  a full rebuild (`logbook index --rebuild`) because vectors do not mix across models.
- **Fusion** — `logbook/hybrid.py:search()` is the seam. A reranker belongs there and must
  degrade gracefully when no key/model is available.

## Failure modes worth designing for

| Failure | What it looks like | Guard |
|---|---|---|
| silent index | command succeeds, `last_msg_id` unchanged | `logbook status` after every index |
| stale index | hits cite `msg_id`s that no longer resolve | reindex before quoting old hits |
| corpus poisoning | compaction dumps and boilerplate dominate | row filters in `index.fetch_rows` |
| model mismatch | recall quality drops after a model change | vector-space rebuild, never a partial mix |
| sidecar down | tool errors mid-turn | callers fail open; CLI still works |
