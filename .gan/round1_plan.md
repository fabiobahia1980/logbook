## Acceptance gates (all must pass; any fail = reject)

**G1 Retrieval floor.** Hybrid hit@5 ≥ 90% on **≥100 frozen cases**, 95% CI lower bound ≥ keyword baseline (88%). Current 40 cases / 93% is underpowered — 93 vs 88 is ~2 cases; expand before claiming.

**G2 End-to-end utility.** QA accuracy ≥ 60% on a MABench subset. Evidence: 96.6% R@5 → 17–43% QA proves recall is not the gate. Without G2 this is a search index, not memory.

**G3 Verbatim integrity.** Stored chunk == source span byte-for-byte; no summarizer/LLM call in the write path (`grep -rn 'openai\|anthropic\|llm' ingest/` → empty).

**G4 Two tiers, enumerable.** `$MEM_HOME/state/tiers.json` == `["mined","written"]`; no palace depth. Evidence: hierarchy −7.2pp.

**G5 Read-only transcripts.** `sha256sum -r transcripts/` identical pre/post full ingest.

**G6 Distro shape.** Fresh clone → `./install` → AGENTS.md + skills/ + bin/ present; state only under `$MEM_HOME`; no writes outside (`strace -f -e trace=openat` filtered).

**G7 Incremental.** Append 34 msgs → ≤67 new chunks, ≤6s, **zero** re-embed of old chunk ids (diff id sets).

**G8 Fail open.** Kill sidecar → agent answers "memory unavailable", exit 0; corrupt index → same.

**G9 Hit provenance.** Every `/search` hit has `{date, session_id, source_path}`; null count == 0.

**G10 No env mutation.** `pip freeze` and `$VIRTUAL_ENV` identical pre/post; no pip install into managed venv.

## Verification order

- **P0 (blockers, ~1 day):** G3, G5, G10, G6 — cheap, decidable, catch disqualifiers first.
- **P1:** G4, G7, G9, G8 — scripted behavioral.
- **P2:** G1, G2 — expensive; **G2 gates ship**.

## Cuts

- **AAAK compression** (−12.4pp) — remove.
- **Palace hierarchy beyond 2 tiers** — remove (R4 already covers).
- **"No LLM in loop" as absolute** — keep as default; allow opt-in reranker behind `--rerank`, must beat G1 baseline or be dropped.
- **Retrieval recall as sole acceptance metric** — replaced by G2.
- **Duplicate effort:** Hermes local-recall (8,475 chunks) vs logbook overlap — pick one owner; require dedup test or retire one. Do not ship both.

## Commands

```bash
sha256sum -r transcripts/ > /tmp/pre; ./ingest; sha256sum -r transcripts/ | diff /tmp/pre -
pip freeze > /tmp/a; ./install; pip freeze | diff /tmp/a -
jq -c '.tiers' $MEM_HOME/state/tiers.json          # expect ["mined","written"]
curl -s localhost:$PORT/search?q=X | jq '[.[]|select(.date==null or .session_id==null)]|length'  # expect 0
```

**Ship condition:** P0+P1 green, G1 green, G2 ≥ 60%. Anything else is a demo.