## Acceptance gates (all must pass; any fail = reject)

**G1 Retrieval floor.** Hybrid hit@5 ≥ 90% on **≥100 frozen cases**, 95% CI lower bound ≥ keyword baseline (88%). Current 40 cases / 93% is underpowered — 93 vs 88 is ~2 cases; expand before claiming.

**G2 End-to-end utility.** QA accuracy ≥ 60% on a **locked, version-controlled 30-case stress set** (committed to repo, hash-pinned): ≥10 multi-hop, ≥5 negative/abstain, ≥5 single-fact, ≥10 temporal. No cherry-picking; set frozen before first run. Evidence: 96.6% R@5 → 17–43% QA proves recall is not the gate.

**G3 Verbatim integrity.** Stored chunk == source span byte-for-byte; no summarizer/LLM call in write path (`grep -rn 'openai\|anthropic\|llm' ingest/` → empty).

**G4 Two tiers, enumerable.** `$MEM_HOME/state/tiers.json` == `["mined","written"]`; no palace depth. Evidence: hierarchy −7.2pp.

**G5 Read-only transcripts.** `sha256sum -r transcripts/` identical pre/post full ingest.

**G6 Distro shape.** Fresh clone → `./install` → AGENTS.md + skills/ + bin/ present; state only under `$MEM_HOME`; no writes outside (`strace -f -e trace=openat` filtered).

**G7 Incremental.** Append 34 msgs → ≤67 new chunks, ≤6s, **zero** re-embed of old chunk ids (diff id sets).

**G8 Fail open.** Kill sidecar → agent answers "memory unavailable", exit 0; corrupt index → same.

**G9 Hit provenance.** Every `/search` hit has `{date, session_id, source_path}`; null count == 0.

**G10 No env mutation.** `pip freeze` and `$VIRTUAL_ENV` identical pre/post; no pip install into managed venv.

**G11 Context assembly (new — gates G2).** Prompt builder must: (a) enforce `--max-context-tokens` (default 6k) with deterministic truncation; (b) dedup overlapping hits (Jaccard > 0.8 → keep highest-scoring); (c) emit a per-query log `{query, n_hits, tokens_in, tokens_dropped, overlap_ratio, source_dist}`. Verify: 30-case run produces zero silent truncations and overlap_ratio < 0.3 median. If G2 < 50% while G1 green, architecture lacks grounded reasoning — block, do not tune index.

**G12 Hybrid weighting.** Weights in config, not code. Ablation on frozen 100: vector-only, keyword-only, hybrid; hybrid must beat max(single) by ≥3pp. Log effective weights per query.

## Verification order

- **P0 (blockers, ~1 day):** G3, G5, G10, G6 — cheap, decidable, catch disqualifiers first.
- **P1:** G4, G7, G9, G8, G12 — scripted behavioral.
- **P2:** G11 instrumentation → G1 → G2. **G2 gates ship.**

## Cuts

- **AAAK compression** (−12.4pp) — remove.
- **Palace hierarchy beyond 2 tiers** — remove (R4 covers).
- **"No LLM in loop" as absolute** — keep as default; opt-in reranker behind `--rerank`, must beat G1 baseline or drop.
- **Retrieval recall as sole acceptance metric** — replaced by G2.
- **Duplicate effort:** Hermes local-recall (8,475 chunks) vs logbook — pick one owner; dedup test or retire one.

## Commands

```bash
sha256sum -r transcripts/ > /tmp/pre; ./ingest; sha256sum -r transcripts/ | diff /tmp/pre -
pip freeze > /tmp/a; ./install; pip freeze | diff /tmp/a -
jq -c '.tiers' $MEM_HOME/state/tiers.json          # expect ["mined","written"]
curl -s localhost:$PORT/search?q=X | jq '[.[]|select(.date==null or .session_id==null)]|length'  # expect 0
./eval --set stress30 --log ctx.jsonl --max-context-tokens 6000   # G11+G2
jq -s 'map(.tokens_dropped)|add' ctx.jsonl          # expect 0
```

**Ship condition:** P0+P1 green, G11 green, G1 green, G2 ≥ 60% on locked set. Anything else is a demo.