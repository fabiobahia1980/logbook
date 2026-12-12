## Revised plan

**Scope split**
- **Memory acceptance:** R1–R10 minus end-to-end QA. Gates M1–M10.
- **Consumer gate C1:** end-to-end QA, owned by agent layer; blocks agent product, not memory ship.

**Memory gates**
- **M1 Verbatim integrity.** Stored chunk == source span byte-for-byte; `grep -rn 'openai\|anthropic\|llm' ingest/` empty.
- **M2 Read-only transcripts.** `sha256sum -r transcripts/` identical pre/post full ingest.
- **M3 No env mutation.** `pip freeze` and `$VIRTUAL_ENV` identical pre/post; no pip install into managed venv.
- **M4 Distro shape.** Fresh clone → `./install`; AGENTS.md, skills/, bin/ present; state only under `$MEM_HOME`; `strace -f -e trace=openat` shows no writes outside.
- **M5 Two tiers.** `$MEM_HOME/state/tiers.json` == `["mined","written"]`; no palace depth.
- **M6 Incremental.** Append 34 msgs → ≤67 new chunks, ≤6s, zero re-embed of old chunk ids.
- **M7 Fail open.** Kill sidecar / corrupt index → agent answers “memory unavailable”, exit 0.
- **M8 Provenance.** Every `/search` hit has `{date, session_id, source_path}`; null count == 0.
- **M9 Retrieval quality**
  - **M9a Recall:** hybrid hit@5 ≥90% on ≥100 frozen cases; 95% CI lower ≥88%; hybrid beats max(single) by ≥3pp.
  - **M9d Relevance ranker (new P1 gate):** local non-generative ranker reranks top-50; p95 ≤50ms CPU; no network/LLM; trained on dev split only. Features: hybrid score, BM25, embedding cosine, keyword overlap, recency, session cohesion. Rebuttal: a sub-50ms cross-encoder is not mandatory; a local feature ranker meets R2 and the latency budget.
  - **M9b Precision:** P@5 ≥60% mean, lower bound ≥55% on frozen set with adjudicated binary labels. If M9d fails, memory may ship only as recall-only with P@5 ≥45% lower ≥40% and C1 blocked.
  - **M9c Relevance filter:** calibrated threshold on dev split; log per query `score`, `kept`, `dropped`.
- **M10 Context assembly + joint SLO.** 8k configurable cap; per-session K=3; dedup exact hash + MinHash near-dup Jaccard ≥0.9 at assembly only (storage stays verbatim); log `dropped_duplicate`, `dropped_budget`; budget overflow emits `insufficient_context: true`. Joint gate on frozen100 multi-session: R@5 ≥90%, P@5 ≥60%, `insufficient_context` ≤10%, zero silent drops. Stress on 50 real multi-session threads sampled from 3,677 messages + 50 synthetic edge cases; max tokens ≤8192.

**C1 (parallel, does not gate P0/P1)**
- Prompt contract v1 in AGENTS.md: answer schema, abstain rule, citation date+session, no silent truncation.
- Eval: N ≥100 locked cases (≥30 multi-hop, ≥15 negative/abstain, ≥20 single-fact, ≥35 temporal), hash-pinned, temp 0, 3 seeds, graded rubric, mean + 95% CI. Pass: lower bound ≥50% AND ≥2× no-memory baseline.
- Recovery ladder if C1 fails while M9 green: prompt v2; opt-in reranker behind `--rerank`; escalate to agent-layer owner.

**Order**
- **P0 (1 day):** M1, M2, M3, M4.
- **P1:** M5, M6, M7, M8, M9a, M9d, M9b, M9c, M10 joint.
- **P2:** C1.

**Cuts**
- AAAK compression (−12.4pp).
- Palace hierarchy beyond 2 tiers.
- “No LLM in loop” as absolute — default; local non-generative ranker allowed.
- Hard 6k cap + Jaccard 0.8 dedup — replaced by 8k configurable + hash/near-dup assembly dedup + explicit `insufficient_context`.
- Unbounded “never drop same session/date” — replaced by per-session K=3 + budget guard.
- N=30 G2 — replaced by N≥100 with seeds/CI.
- Duplicate Hermes local-recall vs logbook — pick one owner; dedup test or retire.

**Commands**
```bash
sha256sum -r transcripts/ > /tmp/pre; ./ingest; sha256sum -r transcripts/ | diff /tmp/pre -
pip freeze > /tmp/a; ./install; pip freeze | diff /tmp/a -
jq -c '.tiers' $MEM_HOME/state/tiers.json
curl -s localhost:$PORT/search?q=X | jq '[.[]|select(.date==null or .session_id==null)]|length'
./eval --set frozen100 --seeds 3 --temp 0 --rerank feature --metrics hit@5,precision@5,insufficient_context --latency-p95 50 --log ctx.jsonl
jq -s '[.[]|select(.insufficient_context==true)]|length/100' ctx.jsonl   # expect ≤0.10
./stress --temporal --real 50 --synthetic 50 --cap 8192 --per-session 3 --near-dup 0.9
```

**Ship condition:** P0+P1 green, including M9d latency and M10 joint SLO → memory ships. C1 lower bound ≥50% → agent product ships. Anything else is a demo.