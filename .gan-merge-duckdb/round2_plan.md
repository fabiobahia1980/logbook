## Plan

**Decision: reject DuckDB merge now; no optional backend.** Measured: DuckDB vector p50 1.81 ms vs Chroma 57 ms; store 55 vs 95 MB; DuckDB vector hit@5 24/40 vs Chroma 29/40 (UNRESOLVED harness caveat); DuckDB FTS 0/20; hybrid 37/40. Since hybrid needs FTS, DuckDB cannot replace the stack; adding it as vector-only creates two pipelines for an unmeasured latency need. Assumed: 67 ms p50 is acceptable — no user-pain metric exists. Revisit only after G1 and a measured p95 complaint.

**G1 — resolve first.**
1. Add `logbook eval --backend {chroma,duckdb} --exact --dump-topk 5 --seed N`; force one embedding call path.
2. Export Chroma query embeddings; load exact vectors into DuckDB; do not re-embed.
3. Compare SHA256 embeddings, metric (cosine/L2), normalization, dtype, exact top-5 IDs/scores. Then HNSW with fixed `ef_search`, deterministic tie-break, 3 repeats.

```bash
logbook eval --backend chroma --exact --dump-topk 5 --out /tmp/c.jsonl
logbook eval --backend duckdb --exact --dump-topk 5 --out /tmp/d.jsonl
python tools/compare_topk.py /tmp/c.jsonl /tmp/d.jsonl --require-embedding-hash
```

Acceptance: exact top-5 identical; any divergence has a failing case ID and named cause. HNSW variance quantified separately. If DuckDB exact is below Chroma by any case, close adoption.

**G2 — expand cases.** Freeze 60 held-out cases to 100. `logbook eval --cases cases100.json --report hit5,mrr`. Acceptance: hit@5/MRR reported; P@5 marked **blocked/unmeasured** until 200 pooled human top-5 labels exist.

**G3 — answer contract.** Add to `AGENTS.md`: answer only from retrieved chunks, cite chunk IDs, abstain when unsupported. Create locked `qa30.jsonl` (15 answerable, 15 unanswerable). Acceptance: every output cites or abstains; manual audit records citation correctness; baseline frozen before thresholds.

**G4 — memory hygiene.** `wc -c MEMORY.md USER.md`; archive overflow to `memory/archive/YYYY-MM.md`. Acceptance: both <90% budget and `logbook agent-selftest --memory` exits 0 after reload.

**G5 — push.** Attended turn only: `git push`; then `git rev-parse HEAD` and `git ls-remote origin HEAD`. Acceptance: equal in attended turn; otherwise record `BLOCKED`, do not claim fixed.

**G6 — retire old system.** `du -sh $RETIRED_DIR`; write manifest; `rm -rf $RETIRED_DIR`. Acceptance: `rg $RETIRED_DIR` finds no live reference; disk freed.

**G7 — index lag.** Do not add `logbook flush`; critique is valid — it contradicts no-server/sidecar isolation and by-design lazy indexing. Document lag in `AGENTS.md`; add post-session check: `logbook index --incremental` then query new chunk. Acceptance: session-end write queryable <2 s; sidecar healthy.

Critique rebuttal: no material invalid points; all accepted and folded in.