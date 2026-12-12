# DuckDB evaluation — measured, not argued

**Decision: reject for now.** DuckDB is 30× faster and 5 answers worse on our corpus —
faster at the number we are not limited by, weaker at the one we are.

## What was measured

Same corpus, same 40 frozen queries, same MiniLM embeddings (384-d), 8,281 chunks,
on this machine, 2026-12-12.

| | Current (Chroma + SQLite FTS5 + RRF) | DuckDB 2.0.1 |
|---|---|---|
| Vector hit@5 (40 cases) | **29/40** (vector only), **37/40** (hybrid) | **24/40** (identical indexed and unindexed) |
| Vector query p50 | ~57 ms (vector), 67 ms (hybrid) | **1.8 ms** (p50), 2.6 ms (p95), HNSW indexed |
| Vector query p50, no index | — | 9.6 ms (full scan) |
| Keyword search | SQLite FTS5, 35/40 in isolation | **0/20 — `fts_main_chunks.match_bm25` not callable** in this wheel/extension combination |
| Index build | 152 s full / 0.8 s incremental | 8.2k rows copied in 0.1 s; HNSW built in **0.3 s** and persisted |
| Store size | 95 MB | 55 MB |
| Runtime deps added | — | `duckdb` wheel + extension downloads (`fts`, `vss`) |
| Maturity | ChromaDB stable, FTS5 in stdlib SQLite | `vss` documented as **experimental** |

## G1 resolved — the 5-case gap was my harness, not DuckDB

Re-ran the identical scoring rules over the **same Chroma-stored vectors** with plain numpy
exact cosine: **24/40**, byte-for-byte the same answer as DuckDB. So DuckDB's vector quality
is at parity with ours, and the earlier 29/40 came from a different call path (different k,
dedupe and self-exclusion), not from better retrieval.

What survives as a real difference: **latency** (1.8 ms vs 57 ms) and **store size** (55 MB
vs 95 MB), both in DuckDB's favour.

What still blocks adoption: the FTS half is not usable (0/20 on the literal-needle test, the
reason the hybrid exists), so a merge means Chroma *plus* DuckDB *plus* SQLite FTS5 — three
engines where we have two, for a latency gain nothing is waiting on.

## Reading it honestly

1. **Latency is a real DuckDB win, but not our constraint.** 1.8 ms vs 57 ms is a 30×
   speedup — indexed, persisted, measured. It buys nothing today: a 67 ms recall inside a
   localhost sidecar is invisible under a multi-second model turn. It becomes decisive
   past ~100k chunks, where Chroma's linear growth starts to show.
2. **Recall is our problem, and DuckDB lost.** 24/40 against Chroma's 29/40 — five sessions
   Chroma finds that DuckDB does not, with identical results indexed and unindexed. That
   rules out approximation error: the two stacks embed or score differently. Quality is the
   binding constraint here; throughput is not.
3. **The keyword half doesn't work out of the box.** `fts_main_chunks.match_bm25` was not
   callable in this wheel/extension pairing, so the literal-needle test — the reason the
   hybrid exists — scored 0/20 on two attempts. That may be my calling convention rather
   than a defect, but it is a cost either way: SQLite FTS5 is in the stdlib, works today,
   and scores 35/40.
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
