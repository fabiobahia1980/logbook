**DECISION: REJECT DuckDB for production. No migration. Keep ChromaDB PersistentClient + SQLite FTS5 + RRF.**

**Critique disposition**
- Valid and fixed: DuckDB VSS is experimental; community HNSW extensions add ABI/memory-leak risk; cold-start was omitted; wheel/extension footprint was hand-waved; Chroma bulk export is brittle; dual-run doubles test surface; raw SQL loses collection/metadata APIs. Therefore: no production cutover and no open-ended spike.
- Rebutted: “orders of magnitude” risk and “gates impossible” are unquantified; published benchmarks are not local evidence; wheel install size is not store size. These do not change rejection.

**Evidence**
At 8,281 chunks / 95 MB / 67–70 ms p50 / 93% hit@5, DuckDB’s advantage is analytical scans and joins, not small-scale single-query ANN. VSS is experimental; community HNSW adds ABI risk; “one file” ignores ~15 MB+ wheels and extension binaries; cold start must reload the HNSW graph. Replacing Chroma alone leaves SQLite FTS5, so engine count stays 2 and the sidecar stays. Replacing both requires message-level BM25 parity plus raw SQL wrappers, increasing code and risk. No material gain at this scale.

**What DuckDB would replace / not replace**
- Would replace: chunk ANN only.
- Would not replace: SQLite FTS5 message BM25, RRF fusion, eval harness, sidecar isolation, launchd/cron, read-only transcripts. That is not the bottleneck.

**Migration path**
None. Do not add `duckdb` to dependencies. Keep one runtime dependency surface (`chromadb`) and existing sidecar. No rollback needed.

**Future revisit gates** — only if scale/workload changes, e.g. >100k chunks or analytical joins over memory:
- Cold-start sidecar ready ≤ current +100 ms; warm p50 ≤60 ms session/needle.
- Hybrid hit@5 ≥93%; no frozen case regression >1; `logbook eval` ≥19/20 session, ≥16/20 needle.
- Store ≤95 MB excluding wheels; total install ≤ current +20 MB.
- Direct runtime deps ≤1; transitive deps ≤ measured Chroma count; MIT-compatible only.
- Message-level BM25 parity on frozen literal cases; chunk-only FTS fails.
- Fail-open to Chroma+SQLite preserved; no experimental VSS in critical path; store-layer LOC ≤ current +10%.

**Plain answer:** At 8k chunks, there is no material gain. DuckDB is not worth experimental/extension risk or migration complexity. Reject.