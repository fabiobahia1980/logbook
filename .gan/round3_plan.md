## Scope split (fixes the G2/G11 coupling)

- **Memory-system acceptance (this review):** R1–R10 minus end-to-end QA. Gates M1–M9.
- **Consumer-integration gate (C1):** end-to-end QA, owned by the agent layer, requires a versioned prompt contract in AGENTS.md. C1 blocks the *agent product*, not the memory-system ship. This removes the deadlock.

## Memory-system gates (all must pass)

- **M1 Verbatim integrity.** Stored chunk == source span byte-for-byte; `grep -rn 'openai\|anthropic\|llm' ingest/` empty.
- **M2 Read-only transcripts.** `sha256sum -r transcripts/` identical pre/post full ingest.
- **M3 No env mutation.** `pip freeze` and `$VIRTUAL_ENV` identical pre/post; no pip install into managed venv.
- **M4 Distro shape.** Fresh clone → `./install`; AGENTS.md, skills/, bin/ present; state only under `$MEM_HOME`; `strace -f -e trace=openat` shows no writes outside.
- **M5 Two tiers.** `$MEM_HOME/state/tiers.json` == `["mined","written"]`; no palace depth.
- **M6 Incremental.** Append 34 msgs → ≤67 new chunks, ≤6s, zero re-embed of old chunk ids (id-set diff).
- **M7 Fail open.** Kill sidecar / corrupt index → agent answers "memory unavailable", exit 0.
- **M8 Provenance.** Every `/search` hit has `{date, session_id, source_path}`; null count == 0.
- **M9 Retrieval floor.** Hybrid hit@5 ≥ 90% on **≥100 frozen cases**, 95% CI lower bound ≥ keyword baseline (88%); hybrid beats max(single) by ≥3pp; weights in config, logged per query.

## Consumer-integration gate C1 (blocks agent product, not memory ship)

- **Prompt contract v1** committed to AGENTS.md: answer schema, abstain rule, citation requirement (date+session), no silent truncation.
- **Context budget:** default 8k tokens, configurable. Truncation must emit `insufficient_context: true` — never silent. Dedup only exact content-hash duplicates (Jaccard > 0.95); never drop a chunk sharing session/date with a kept chunk on temporal queries. (Fixes span-loss from 0.8 Jaccard + 6k cap.)
- **Eval:** N ≥ 100 locked cases (≥30 multi-hop, ≥15 negative/abstain, ≥20 single-fact, ≥35 temporal), hash-pinned, frozen before first run. Temperature 0, 3 seeds, graded rubric (exact-match single-fact; rubric 0–2 multi-hop). Report mean + 95% CI. Pass: lower bound ≥ 50% AND ≥ 2× no-memory baseline.
- **Recovery ladder if C1 fails while M9 green:** (1) prompt contract v2 with structured reasoning scaffold; (2) opt-in reranker behind `--rerank`, must beat M9 or drop; (3) escalate to agent-layer owner. No permanent block; memory ships on M-gates with C1 status documented.

## Order

- **P0 (1 day):** M1, M2, M3, M4.
- **P1:** M5, M6, M7, M8, M9.
- **P2:** C1 (parallel; does not gate P0/P1).

## Cuts

- AAAK compression (−12.4pp).
- Palace hierarchy beyond 2 tiers.
- "No LLM in loop" as absolute — default; opt-in reranker behind flag.
- Hard 6k cap + Jaccard 0.8 dedup — replaced by 8k configurable + hash dedup + explicit `insufficient_context`.
- N=30 G2 — replaced by N≥100 with seeds/CI.
- Duplicate Hermes local-recall vs logbook — pick one owner; dedup test or retire.

## Commands

```bash
sha256sum -r transcripts/ > /tmp/pre; ./ingest; sha256sum -r transcripts/ | diff /tmp/pre -
pip freeze > /tmp/a; ./install; pip freeze | diff /tmp/a -
jq -c '.tiers' $MEM_HOME/state/tiers.json
curl -s localhost:$PORT/search?q=X | jq '[.[]|select(.date==null or .session_id==null)]|length'
./eval --set frozen100 --seeds 3 --temp 0 --log ctx.jsonl
jq -s 'map(.tokens_dropped)|add' ctx.jsonl   # expect 0; any >0 must have insufficient_context:true
```

**Ship condition:** P0+P1 green → memory system ships. C1 lower bound ≥ 50% → agent product ships. Anything else is a demo.