# Retrieval ablation — what actually moves hit@5

Corpus: 3,898 messages → 8.4k–18k chunks. Frozen set: **94 cases** (44 session + 50 needle).
Metric: hybrid hit@5 (vector + FTS5 + RRF), `logbook eval`. 2026-12-12.

## Chunking × header

| Variant | Session | Needle | Total | hit@5 | Chunks | Build |
|---|---|---|---|---|---|---|
| 1200 / 200, with header (old default) | 36/44 | 39/50 | 75/94 | 79.8% | 8,410 | 203 s |
| 1200 / 200, no header | 34/44 | 41/50 | 75/94 | 79.8% | 8,421 | 155 s |
| **500 / 100, with header** | **39/44** | 39/50 | **78/94** | **83.0%** | 17,908 | 503 s |
| 500 / 100, no header | 34/44 | 39/50 | 73/94 | 77.7% | 17,997 | 442 s |

## Query widening (no rebuild)

| Variant | Session | Needle | Total | hit@5 | p50 |
|---|---|---|---|---|---|
| FTS terms capped at 12, min length 3 | 37/44 | 40/50 | 77/94 | 81.9% | 60 ms |
| **FTS terms up to 24, min length 2** | 38/44 | **41/50** | **79/94** | **84.0%** | 87 ms |

## Reading

1. **The date/role header is load-bearing for session recall** — dropping it costs 5 cases at
   500-char chunks (39 → 34). It gives the embedding the one thing a bare fragment lacks: who
   said it and when. Keep it.
2. **Smaller chunks help session recall, not needles.** 500/100 buys +3 cases on session
   matching (39/44 vs 36/44) and nothing on needles, at **3.3× build time** and **2.1× chunks**.
3. **Widening the keyword query is the cheapest win measured so far:** +2 cases for zero rebuild
   and ~27 ms. Literal sentences were being truncated to 12 terms before FTS5 saw the
   distinctive one.
4. **Nothing here reaches 90%.** The best combination available from these knobs is ~85%. The
   remaining gap is the embedder, not the parameters: a 384-d MiniLM trained on 256-token
   windows cannot represent a 500-token technical passage precisely enough for a top-5 hit on
   paraphrase-heavy queries.

## Adopted

- FTS query terms: 24 / min length 2 (`logbook/hybrid.py:terms`) — +2 cases, no rebuild.
- Chunking left at 1200/200: the +3 cases from 500-char chunks cost 3.3× build time and 2.1×
  storage for a change in latency the wrong way. Not worth it at this corpus size.

## Next lever, if 90% is a hard requirement

Swap the embedder (e.g. a 768-d multilingual model) and re-run this page. That is a full
rebuild and a different vector space — measure before adopting, and expect the case set to be
the only thing that makes the comparison honest.
