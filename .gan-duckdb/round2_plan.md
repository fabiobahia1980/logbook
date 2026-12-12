**DECISION: PARTIALLY ADOPT — time-boxed DuckDB spike only; no production cutover now.**

**Critique disposition**
Valid: we did not measure the sidecar/GRPC tax; dependency count should be transitive, not direct; message-vs-chunk FTS is a real semantic risk; two engines + sidecar is real complexity. Invalid: “DuckDB will likely be ≤50 ms” and “vindex is production-ready” are unmeasured assertions; DuckDB is not a 2 MB lib and extensions add surface.

**What DuckDB replaces**
- In the spike: **Chroma vector store only** for chunk ANN. It does **not** replace SQLite FTS5 over messages, fusion, eval harness, sidecar isolation, launchd/cron, or read-only transcripts.
- Production adoption is allowed **only if** one DuckDB file replaces **both** Chroma and SQLite FTS5 while preserving message-level BM25 semantics. If it cannot, reject production migration.

**Migration path**
1. Branch; export chunk IDs/text/metadata/384-d embeddings and message FTS rows.
2. Build DuckDB file: `chunks`, `messages`, pinned FTS/BM25, pinned HNSW/VSS or vindex. Record wheel + extension sizes and transitive deps.
3. Sidecar flag `LOGBOOK_STORE=duckdb`; fail open to Chroma+SQLite on any error.
4. Dual-run frozen eval; cut over only if gates pass; rollback by restoring Chroma dir + SQLite.

**Acceptance gates**
- p50 ≤60 ms session and needle (vs 67/70 ms), measured 100+ queries warm/cold.
- Hybrid hit@5 ≥93%; no frozen case regression >1; `logbook eval` ≥19/20 session, ≥16/20 needle.
- Disk ≤95 MB; full rebuild ≤152 s; incremental ≤0.8 s.
- Production engines: 2 → 1; direct runtime deps ≤1 (`duckdb`); transitive deps ≤ measured Chroma count; no server; MIT-compatible only; fail-open preserved.
- FTS gate: message-level BM25 results match SQLite FTS5 on frozen literal cases; chunk-only FTS fails.

**Plain answer:** At 8,281 chunks, no material production gain is proven. Keep Chroma + SQLite FTS5; run the spike only to price the sidecar tax and test the one-file replacement.