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
| M9a hit@5 ≥90% | ❌ | **84%** hybrid on 94 cases (79/94): 86% session, 82% needle. Ablation says the remaining gap is the embedder, not tuning |
| M9b P@5 | ❌ | never measured |
| M10 context assembly | ❌ | not implemented (consumer-layer concern) |
| C1 end-to-end QA | ❌ | never measured; this is the number that decides whether it actually helps |
| M9b P@5 | ⛔ blocked | no human-labelled relevance set exists; hit@1 (54% needle) is the available proxy |

**Reading (updated 2026-12-12):** the tightened 94-case set drops hit@5 to **82%**, so M9a
now fails its own 90% bar — the 93% figure did not survive a wider sample. That is the honest
number and it moves retrieval quality, not the consumer contract, to the top of the queue.
6 of 8 store gates are met. The two that matter for usefulness — precision and
end-to-end answer quality — are unmeasured, which is exactly the trap that discredited the
upstream project. Do not repeat it: publish the split, and label retrieval numbers as retrieval.

## Next actions, in order

1. **Raise hit@5 from 82% to the 90% bar.** Options, cheapest first: (a) overlap-aware chunking
   (500-char windows instead of 1,200), (b) embed the chunk body without the date/role header,
   (c) add a second retrieval signal only if (a)+(b) fail. Each is measurable against the
   94-case set in ~4 minutes.
2. **Write the C1 answer contract** (cite retrieved ids or abstain, no silent truncation) and
   run a 30-case locked QA set — enough to distinguish 17% from 60%.
3. ~~Pick one owner for memory~~ — **done**: `logbook` is the product, `local-recall` is retired.
