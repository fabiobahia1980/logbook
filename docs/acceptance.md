# Acceptance gates — adjudicated

Produced by an adversarial loop (planner `deepseek-v4.1-flash-1017` vs adversary
`qwen3.7-flash`, 5 rounds). The loop **never reached PASS**: each revision raised the bar
(a ranker gate, an 8k budget, a 100-case locked set). This file is the referee's cut — gates
that survive scrutiny, with their real status — not the adversary's wish list.

## What the adversary got right

| Finding | Round | Verdict |
|---|---|---|
| Gating on retrieval recall alone ignores the 17% / 26–43% end-to-end QA evidence | 1 | **Accepted** → scope split (below) |
| "Fail open" was undefined: no fallback behaviour, no timeout | 1 | **Accepted** → M7 now specifies exit code, stderr, and behaviour |
| Precision (P@5) was never measured; recall alone can be gamed by fat chunks | 3 | **Accepted** → M9b added, unmeasured |
| Two overlapping systems (`local-recall` + `logbook`) will rot | 5 | **Accepted** → owner decision required |
| Near-duplicate sessions inflate the context budget | 4 | **Accepted** → M10 |

## What the adversary inflated

| Demand | Why cut |
|---|---|
| Mandatory trained local ranker (M9d) | Solves a problem we have not demonstrated. Our failure mode is *missing* hits (28% on vectors), not rank noise. Requires training data we do not have. **Deferred**, not gated. |
| P@5 ≥60% with adjudicated binary labels | Needs a human-labelled set that does not exist; blocks shipping on unbuilt measurement. Kept as a *tracked metric*, not a gate. |
| 100-case locked set + 3 seeds + CI | Our frozen set is 40 cases. Grow it *while* using it; do not gate on a set we have not built. |
| 8k context assembly with stress harness (M10) | No consumer assembles context yet. Gate belongs to the consumer layer (C1), not the memory store. |

## The split that survived

| Layer | Gates | Ships when |
|---|---|---|
| **Memory store** | M1–M8 (integrity, isolation, distro, incremental, fail-open, provenance) | P0+P1 green |
| **Retrieval quality** | M9a (hit@5), M9b (P@5, tracked) | measured, ≥90% hit@5 |
| **Consumer / agent** | C1 (end-to-end QA) | ≥50% lower bound vs 2× no-memory baseline |

The point of the split: the store can be *correct* while the agent is still *bad at using it*.
MemPalace conflated the two and shipped the first as proof of the second.

## Status today (measured, not aspirational)

| Gate | Status | Evidence |
|---|---|---|
| M1 verbatim | ✅ | chunks are slices of source rows; no summarizer in the path |
| M2 read-only | ✅ | `sqlite3 …?mode=ro`; source hash unchanged across a 3,677-message ingest |
| M3 no env mutation | ✅ | install is `pip install -e .` into the repo's own `.venv` |
| M4 distro shape | ✅ | fresh clone + `bin/logbook-bootstrap.sh`; all state under `$MEM_HOME` |
| M5 two tiers | ✅ | mined (`store/`) + written (`notes/`); no hierarchy |
| M6 incremental | ✅ | 34 msgs → 67 chunks in **6.0 s**, watermark advanced |
| M7 fail open | ⚠️ partial | CLI has no sidecar dependency; the agent-tool fallback lives in `local-recall`, not here |
| M8 provenance | ⚠️ partial | date + session on every hit; `source_path` not carried |
| M9a hit@5 ≥90% | ⚠️ | **93%** hybrid — but on 40 cases, not 100 |
| M9b P@5 | ❌ | never measured |
| M10 context assembly | ❌ | not implemented (consumer-layer concern) |
| C1 end-to-end QA | ❌ | never measured; this is the number that decides whether it actually helps |

**Reading:** 6 of 8 store gates are met. The two that matter for usefulness — precision and
end-to-end answer quality — are unmeasured, which is exactly the trap that discredited the
upstream project. Do not repeat it: publish the split, and label retrieval numbers as retrieval.

## Next three actions, in order

1. **Grow the frozen set 40 → 100** and re-measure hit@5 *and* P@5 (half a day; the harness exists).
2. **Write the C1 prompt contract** into `AGENTS.md` (abstain rule, citation, no silent truncation)
   and run 30 locked QA cases — 30 is enough to see whether it is 17% or 60%.
3. **Pick one owner** for memory: `logbook` (product) with `local-recall` as its Hermes adapter,
   or the reverse. Two systems with the same engine is the only certain failure.
