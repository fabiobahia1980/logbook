**DECISION: REJECT adoption now.** No material gain at 8,281 chunks; migration risk exceeds benefit.

**Evidence**
- Current p50 is 67 ms session / 70 ms needle; hybrid hit@5 is 93% (vector 72%, keyword 88%). At this scale Chroma is not the bottleneck.
- DuckDB VSS HNSW is officially **experimental**; community alternatives add extension/version risk. Published small-scale single-query latency is mixed and generally not better than Chroma.
- DuckDB FTS would not cleanly replace current keyword search: SQLite FTS5 indexes **messages**, while DuckDB FTS would index **chunks**. That changes semantics and risks the 88% keyword / 93% hybrid result.
- Replacing Chroma with DuckDB would swap one dependency for DuckDB + VSS/community extension, keep the sidecar, keep launchd/cron, and require a full re-embed/reindex/eval cycle. Dependency surface is not materially reduced.
- Unifying vector + keyword in DuckDB would add experimental/community extensions and a new failure mode for a 95 MB, 8k-chunk corpus. Not justified by 67–70 ms.

**What DuckDB replaces:** nothing in production. It does **not** replace SQLite FTS5 over messages, the eval harness, sidecar isolation, launchd, or nightly cron.

**Revisit triggers**
- Corpus >100k chunks, or need SQL joins/analytics over chunks.
- DuckDB VSS HNSW exits experimental and shows p50 ≤50 ms on this corpus.
- A single-file DuckDB design demonstrably removes Chroma **and** SQLite FTS without changing keyword semantics.

**If revisited, migration path**
1. Branch; export chunk IDs, text, metadata, 384-d embeddings from Chroma.
2. Build DuckDB file: chunks table + HNSW (VSS/vindex) + persistent BM25 (tantivy) over chunk text.
3. Run sidecar against DuckDB; keep Chroma + SQLite FTS as fail-open fallback.
4. Dual-run frozen eval; cut over only if gates pass; rollback by restoring Chroma file.

**Acceptance gates for any future adoption**
- p50 ≤60 ms session and needle (vs 67/70 ms).
- Hybrid hit@5 ≥93%; no frozen case regression >1; eval PASS ≥19/20 session and ≥16/20 needle.
- Disk ≤95 MB; full rebuild ≤152 s; incremental ≤0.8 s.
- Dependency count ≤ current (chromadb + stdlib sqlite3); no server; fail-open preserved; MIT only.
- Sidecar isolation, read-only transcripts, launchd KeepAlive, nightly cron unchanged.

**Plain answer:** at 8k chunks, DuckDB is not worth it. Keep Chroma + SQLite FTS5.