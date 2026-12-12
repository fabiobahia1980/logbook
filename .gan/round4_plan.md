## Scope split

- **Memory-system acceptance:** R1–R10 minus end-to-end QA. Gates M1–M10.
- **Consumer-integration gate C1:** end-to-end QA, owned by agent layer; blocks agent product, not memory ship.

## Memory-system gates

- **M1 Verbatim integrity.** Stored chunk == source span byte-for-byte; `grep -rn 'openai\|anthropic\|llm' ingest/` empty.
- **M2 Read-only transcripts.** `sha256sum -r transcripts/` identical pre/post full ingest.
- **M3 No env mutation.** `pip freeze` and `$VIRTUAL_ENV` identical pre/post; no pip install into managed venv.
- **M4 Distro shape.** Fresh clone → `./install`; AGENTS.md, skills/, bin/ present; state only under `$MEM_HOME`; `strace -f -e trace=openat` shows no writes outside.
- **M5 Two tiers.** `$MEM_HOME/state/tiers.json` == `["mined","written"]`; no palace depth.
- **M6 Incremental.** Append 34 msgs → ≤67 new chunks, ≤6s, zero re-embed of old chunk ids.
- **M7 Fail open.** Kill sidecar / corrupt index → agent answers "memory unavailable", exit 0.
- **M8 Provenance.** Every `/search` hit has `{date, session_id, source_path}`; null count == 0.
- **M9 Retrieval quality (split).**
  - **M9a Recall:** hybrid hit@5 ≥ 90% on ≥100 frozen cases; 95% CI lower bound ≥ keyword baseline (88%); hybrid beats max(single) by ≥3pp.
  - **M9b Precision:** Precision@5 ≥ 60% on the same frozen set with binary relevance labels (≥2 annotators, adjudicated; hash-pinned). Report mean + 95% CI; lower bound ≥ 55%.
  - **M9c Relevance filter:** pre-assembly filter drops chunks below calibrated score threshold; threshold set on dev split to achieve P@5 ≥ 60% at R@5 ≥ 90%; logged per query (`score`, `kept`, `dropped`).
- **M10 Context assembly stress.** Temporal multi-session queries against 8k cap: per-session cap K=3 chunks; if budget exceeded, emit `insufficient_context: true`; no unbounded growth. Dedup only exact content-hash duplicates. Test 50 synthetic multi-session threads; assert max tokens ≤ 8192 and zero silent drops.

## C1 (parallel, does not gate P0/P1)

- Prompt contract v1 in AGENTS.md: answer schema, abstain rule, citation (date+session), no silent truncation.
- Context budget 8k configurable; truncation emits `insufficient_context: true`.
- Eval: N ≥ 100 locked cases (≥30 multi-hop, ≥15 negative/abstain, ≥20 single-fact, ≥35 temporal), hash-pinned, temp 0, 3 seeds, graded rubric, mean + 95% CI. Pass: lower bound ≥ 50% AND ≥ 2× no-memory baseline.
- Recovery ladder if C1 fails while M9 green: prompt v2 scaffold; opt-in reranker behind `--rerank`; escalate to agent-layer owner.

## Order

- **P0 (1 day):** M1, M2, M3, M4.
- **P1:** M5, M6, M7, M8, M9a, M9b, M9c, M10.
- **P2:** C1.

## Cuts

- AAAK compression (−12.4pp).
- Palace hierarchy beyond 2 tiers.
- "No LLM in loop" as absolute — default; opt-in reranker behind flag.
- Hard 6k cap + Jaccard 0.8 dedup — replaced by 8k configurable + hash dedup + explicit `insufficient_context`.
- Unbounded "never drop same session/date" rule — replaced by per-session cap K=3 + budget guard.
- N=30 G2 — replaced by N≥100 with seeds/CI.
- Duplicate Hermes local-recall vs logbook — pick one owner; dedup test or retire.

## Commands

```bash
sha256sum -r transcripts/ > /tmp/pre; ./ingest; sha256sum -r transcripts/ | diff /tmp/pre -
pip freeze > /tmp/a; ./install; pip freeze | diff /tmp/a -
jq -c '.tiers' $MEM_HOME/state/tiers.json
curl -s localhost:$PORT/search?q=X | jq '[.[]|select(.date==null or .session_id==null)]|length'
./eval --set frozen100 --seeds 3 --temp 0 --metrics hit@5,precision@5 --log ctx.jsonl
jq -s 'map(.tokens_dropped)|add' ctx.jsonl   # expect 0; any >0 must have insufficient_context:true
./stress --temporal --threads 50 --cap 8192 --per-session 3
```

**Ship condition:** P0+P1 green (M9b lower bound ≥ 55%) → memory system ships. C1 lower bound ≥ 50% → agent product ships. Anything else is a demo.