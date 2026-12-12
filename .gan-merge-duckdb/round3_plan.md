## Plan

**Decision: reject DuckDB merge.** Measured: DuckDB FTS `match_bm25` uncallable → 0/20 needle; hybrid 37/40 is the product, so DuckDB cannot replace the stack. Vector-only DuckDB = second pipeline + wheel + extension downloads for a latency gain with **no measured user pain** (no SLO exists — assumed, not measured). Latency is not the load-bearing reason; FTS failure + complexity is. Revisit trigger: working FTS wheel, or a measured p95 complaint. No optional backend.

**G1 — resolve with a throwaway script, not shipped tooling.** The 5-case gap may be harness artifact. Do not add `--backend` flags or `compare_topk.py`.
1. Re-run Chroma through the exact DuckDB harness call path, and DuckDB through Chroma's path, one-off in `/tmp`.
2. If Chroma drops to 24/40 → artifact, close.
3. If gap persists: compare per-query embedding SHA256, metric (cosine vs L2), normalization, dtype.
```bash
python /tmp/g1_rerun.py --path duckdb-harness --backend chroma --out /tmp/c2.jsonl
python /tmp/g1_rerun.py --path chroma-harness --backend duckdb --out /tmp/d2.jsonl
```
Acceptance: identical embedding hashes + metric → exact top-5 match within 1e-6 score tolerance (ties allowed). HNSW recall@5 vs exact measured **separately**, not required identical. Any case below Chroma exact → close adoption permanently.

**G2.** Freeze 60 held-out cases → 100. `logbook eval --cases cases100.json --report hit5,mrr`. P@5 stays **BLOCKED/unmeasured** (no labels). Acceptance: hit@5 and MRR printed; no P@5 claim.

**G3.** Programmatic gate, not manual audit. Add to `AGENTS.md`: cite retrieved chunk IDs or abstain. Locked `qa30.jsonl` (15 answerable / 15 not). Deterministic checks: every cited ID ∈ retrieved set (regex + set membership); abstain via locked phrase list; unanswerable → abstain. Acceptance: 30/30 pass these checks. Human audit records citation *correctness* as secondary metric only, not the gate.

**G4.** `wc -c MEMORY.md USER.md`; archive overflow to `memory/archive/YYYY-MM.md`. Acceptance: both <90% budget; `logbook agent-selftest --memory` exit 0.

**G5.** Constraint, not fix — but test it. Unattended: `git push --dry-run`; if exit≠0, configure launchd-safe credential (osxkeychain helper or deploy key), retest. Acceptance: unattended `git push --dry-run` exit 0. If unachievable, record as accepted constraint in `acceptance.md`, not "fixed."

**G6.** `du -sh $RETIRED_DIR`; write manifest; `rm -rf`. Acceptance: `rg $RETIRED_DIR` finds no live refs; disk freed.

**G7.** Keep lazy indexing (by design, less complexity). Make lag observable and auto-close: session-end write path calls `logbook index --incremental` (measured 0.8 s); sidecar `/health` exposes `last_index_ts`, `pending_writes`. Acceptance: new chunk queryable <2 s after session end; `pending_writes=0`; no new flush command.

**Rebuttals (one line each):** "67 ms acceptable unmeasured" — valid, decision no longer rests on it. "Dual-backend harness complexity" — valid, replaced with throwaway script. "Exact top-5 identical broken" — valid, replaced with 1e-6 tolerance + separate HNSW recall. "G5 mislabel" — valid, reframed as testable constraint. "G7 manual check" — valid, automated at session end. "G3 manual audit" — valid, programmatic gate.