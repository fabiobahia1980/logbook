## Plan

**Decision: do not merge DuckDB now.** Keep Chroma + SQLite FTS5 hybrid as default. Permit DuckDB only as an optional, flag-gated **vector-only** backend after G1 is resolved; reject it as an analytical layer (unmeasured need, added complexity). Measured: DuckDB vector p50 1.81 ms vs Chroma 57 ms; store 55 vs 95 MB; but DuckDB vector hit@5 24/40 vs Chroma vector 29/40 (UNRESOLVED harness caveat), hybrid 37/40, DuckDB FTS 0/20. Since hybrid depends on FTS, DuckDB cannot replace the current stack. Assumed: 67 ms p50 is acceptable; no measured user pain justifies added wheel/extension downloads and EXPERIMENTAL vss.

**G1 — resolve first.**
1. Add `--backend` and `--dump-topk` to `logbook eval`; force one call path: same query text → same embedding function → same top-k extraction.
2. Export the 40 frozen query embeddings from the Chroma path; load those exact vectors into DuckDB. Do not re-embed.
3. Compare per-case top-5 IDs/scores; check cosine vs L2, normalization, dtype, HNSW `ef_search`.

Commands:
```bash
logbook eval --backend chroma --dump-topk 5 --out /tmp/chroma.jsonl
logbook eval --backend duckdb --dump-topk 5 --out /tmp/duck.jsonl
python - <<'PY'
# compare query-embedding hashes, top5 IDs, hit@5 per case
PY
```
Acceptance: both runs report identical embedding hashes; hit@5 reported from same path; any ID divergence has a named root cause. If DuckDB remains >1 case below Chroma after this, close adoption.

**G2 — expand cases.** Freeze 60 new held-out cases to reach 100; report hit@5 and MRR. P@5 stays **unmeasured** until 200 pooled top-5 human judgments exist. Acceptance: `cases100.json` frozen; eval reports hit@5/MRR; P@5 marked blocked, not asserted.

**G3 — answer contract.** Add to `AGENTS.md`: answer only from retrieved chunks, cite chunk IDs, abstain when unsupported. Create locked `qa30.jsonl` (15 answerable, 15 unanswerable). Acceptance: every output cites or abstains; manual audit records citation correctness; baseline frozen before thresholds.

**G4 — memory hygiene.** `wc -c MEMORY.md USER.md`; archive overflow to `memory/archive/YYYY-MM.md`. Acceptance: both below 90% budget; agent reload test passes.

**G5 — push.** In an attended turn: `git push`; acceptance `git rev-parse HEAD == git ls-remote origin HEAD`.

**G6 — retire old system.** `du -sh $RETIRED_DIR`; record manifest; `rm -rf $RETIRED_DIR`. Acceptance: no process/reference remains; disk freed.

**G7 — index lag.** Add `logbook flush` for pending session writes; fail open. Acceptance: write test chunk → flush → query returns it <2 s; sidecar healthy.