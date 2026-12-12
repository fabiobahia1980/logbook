# DuckDB evaluation — measured, not argued

**Decision: reject for now.** DuckDB buys latency we don't need and costs recall we do need.

## What was measured

Same corpus, same 40 frozen queries, same MiniLM embeddings (384-d), 8,281 chunks,
on this machine, 2026-12-12.

| | Current (Chroma + SQLite FTS5 + RRF) | DuckDB 1.x |
|---|---|---|
| Vector hit@5 (40 cases) | **29/40** (vector only), **37/40** (hybrid) | **24/40** (brute-force cosine) |
| Vector query p50 | ~57 ms (vector), 67 ms (hybrid) | **9.6 ms** (p50), 11.2 ms (p95) |
| Keyword search | SQLite FTS5, 35/40 in isolation | **0/20 — `fts_main_chunks.match_bm25` not callable** in this wheel/extension combination |
| Index build | 152 s full / 0.8 s incremental | 8.2k rows loaded in ~3 s; HNSW index did not persist (`duckdb_indexes()` empty) |
| Store size | 95 MB | 55 MB |
| Runtime deps added | — | `duckdb` wheel + extension downloads (`fts`, `vss`) |
| Maturity | ChromaDB stable, FTS5 in stdlib SQLite | `vss` documented as **experimental** |

## Reading it honestly

1. **Latency is not our problem.** A recall that answers in 67 ms through a localhost
   sidecar is invisible to a language model turn that takes seconds. Cutting it to 9.6 ms
   optimises a number nobody is waiting on.
2. **Recall is our problem.** DuckDB's vector path returned 5 fewer correct sessions out of
   40. Our binding constraint is the measured 93% hit@5, not throughput.
3. **The keyword half doesn't work out of the box.** The `fts` extension shipped a
   `match_bm25` that the wheel refused to bind, so the literal-needle test — the reason
   the hybrid exists — scored 0/20. Debugging that is a cost with no matching benefit,
   especially when SQLite FTS5 (already in the stdlib, already working) covers it.
4. **It doesn't reduce component count.** Replacing Chroma alone leaves SQLite FTS5 in
   place; replacing both means reimplementing BM25 parity over chunks and wrapping raw SQL
   in the code that today uses a collection API. Two engines become two engines plus
   migration risk.

## Where DuckDB would actually win

- **>100k chunks**: analytical scans, joins across memory tiers, and columnar aggregation
  become genuinely cheaper than a vector store plus ad-hoc pandas.
- **Wrong-workload queries**: "how many sessions touched repo X in November", "top error
  strings by month" — SQL over memory, not similarity over memory.
- If either becomes a real requirement, re-run this page's benchmark before adopting.

## Adversarial review (planner vs devil's advocate)

Three rounds, three BLOCKs — same non-convergence as every run of this loop. The critic's
strongest points, all folded into the decision above: experimental VSS in a critical path,
unquantified migration cost, double test surface during any dual run, and the "one file"
claim ignoring an extra wheel plus extension binaries.

Transcripts: `.gan-duckdb/round{1,2,3}_{plan,critique}.md`.
