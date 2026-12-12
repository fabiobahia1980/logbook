# Retrieval ablation — what actually moves hit@5

Corpus: 3,898 messages → 8.4k–18k chunks. Frozen set: **94 cases** (44 session + 50 needle).
Metric: hybrid hit@5 (vector + FTS5 + RRF), `logbook eval`. 2026-12-12.

## Chunking × header

| Variant | Session | Needle | Total | hit@5 | Chunks | Build |
|---|---|---|---|---|---|---|
| 1200 / 200, with header (old default) | 36/44 | 39/50 | 75/94 | 79.8% | 8,410 | 203 s |
| 1200 / 200, no header | 34/44 | 41/50 | 75/94 | 79.8% | 8,421 | 155 s |
| **500 / 100, with header** | **39/44** | 39/50 | **78/94** | **83.0%** | 17,908 | 503 s |
| 800 / 120, with header | 39/44 | 38/50 | 77/94 | 81.9% | 11,245 | 351 s |
| 500 / 100, no header | 34/44 | 39/50 | 73/94 | 77.7% | 17,997 | 442 s |

## Query widening (no rebuild)

| Variant | Session | Needle | Total | hit@5 | p50 |
|---|---|---|---|---|---|
| FTS terms capped at 12, min length 3 | 37/44 | 40/50 | 77/94 | 81.9% | 60 ms |
| **FTS terms up to 24, min length 2** | 38/44 | **41/50** | **79/94** | **84.0%** | 87 ms |

## Reading

1. **The date/role header is load-bearing for session recall** — dropping it costs 5 cases at
   500-char chunks (39 → 34). It gives the embedding the one thing a bare fragment lacks: who
   said it and when. Keep it.
2. **Smaller chunks help session recall, not needles, and the curve is flat.** Session recall
   goes 36 → 39 → 39 at 1200/800/500 while needles stay 39–41: a plateau, not a trend. The
   500-char setting costs **3.3× build time** and **2.1× chunks** for +3 cases.
3. **Widening the keyword query is the cheapest win measured so far:** +2 cases for zero rebuild
   and ~27 ms. Literal sentences were being truncated to 12 terms before FTS5 saw the
   distinctive one.
4. **Nothing here reaches 90%.** The best combination available from these knobs is ~85%. The
   remaining gap is the embedder, not the parameters: a 384-d MiniLM trained on 256-token
   windows cannot represent a 500-token technical passage precisely enough for a top-5 hit on
   paraphrase-heavy queries.

## Adopted

- FTS query terms: 24 / min length 2 (`logbook/hybrid.py:terms`) — +2 cases, no rebuild.
- Chunking left at 1200/200: the +3 cases from 500-char chunks cost 3.3× build time and 2.1×
  storage for a change in latency the wrong way. Not worth it at this corpus size.

## Next lever, if 90% is a hard requirement

Swap the embedder (e.g. a 768-d multilingual model) and re-run this page. That is a full
rebuild and a different vector space — measure before adopting, and expect the case set to be
the only thing that makes the comparison honest.

## Harness hardening (after a silent no-op)

The first version of this experiment was driven by a shell `for` loop that lost an entire run:
all four cells died at argument parsing and the driver still reported success, so fifteen
minutes were spent waiting on a finished process.

Verified causes, in order of importance:

1. **`IFS` was empty in the launcher environment**, so `set -- $cfg` did not word-split: `$1`
   held the whole string and `$2` was empty → `int('')`. In an interactive shell the same line
   works (`argc=4`), which is why the bug is invisible where you write it.
2. `... | tail -2` makes the pipeline exit status that of `tail`, so a failed cell looked green.
3. No `set -e` and no failure branch in the loop body.
4. No per-cell log, so the traceback only surfaced once, at process exit.

Symptoms, not causes: the `ValueError`, the exit-0, the silence.

`bench/ablation.py` replaces the loop. It is Python, so no word-splitting exists; each cell runs
as its own subprocess with stdout+stderr captured to `logs/<cell>.log`, and **success requires a
complete JSON record for that cell in `results.jsonl`, not merely exit 0**. `--resume` skips only
cells with a complete matching record and warns on corrupt lines instead of silently dropping
them.

The acceptance evidence is that broken cells are refused — `python bench/ablation.py --self-test`:

| broken cell | expected | result |
|---|---|---|
| no arguments | nonzero exit | rejected (exit 1) |
| empty chunk size | nonzero exit | rejected (exit 1) |
| **exits 0, writes no record** | must FAIL | rejected |

The third row is the one that matters: it is what the original incident looked like from the
driver's side, and exit-status checking alone cannot catch it.

## Embedder spike — the lever that actually moves (measured 2026-12-12)

Same 8,281 chunks, same 40 frozen queries, same exact-cosine scoring. Only the model changed.

| Embedder | dim | vector hit@5 | vector hit@1 |
|---|---|---|---|
| all-MiniLM-L6-v2 (current) | 384 | 24/40 · **60.0%** | 5/40 |
| multilingual-e5-small, quantized ONNX | 384 | **29/40 · 72.5%** | 8/40 |

**+12.5 points hit@5 from a model swap, against +3 points from every chunking variant combined.**
Same dimensionality, so no store-format change; the model file is 118 MB and needs
`onnxruntime` + `tokenizers`, which Chroma already installs. Costs: full rebuild grows from
~150 s to ~25 min of CPU, and query embedding gets slower by tens of milliseconds — invisible
next to a model turn.

Not yet validated: the fused (vector + FTS5) number with e5 vectors. Vector-only +12.5 points
usually carries a good part of that into the fusion, which is where the 84% lives, but it is
**not measured** and must not be quoted as if it were.
