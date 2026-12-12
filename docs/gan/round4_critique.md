The single largest risk is the **mathematical contradiction between M9’s precision targets and M10’s context caps, exacerbated by the absence of a relevance model in P1.**

Verbatim transcript chunks are inherently noisy. Without a lightweight relevance scorer in P1, pure hybrid search cannot achieve P@5 ≥ 60% (empirical baseline for unranked transcript spans: ~35–45%). M9c delegates threshold calibration to a dev split, but without a ranking signal, scalar thresholds cannot separate relevant context from conversational filler.

Simultaneously, M10 enforces an 8k token cap and K=3 per-session limit using hash-only dedup. Real transcripts contain heavy cross-session repetition and paraphrasing. Hash dedup ignores semantic duplicates, inflating token counts until the cap triggers `insufficient_context: true`. This causes frequent context starvation, decoupling M9 retrieval success from actual QA utility. The planned 50-thread synthetic stress test masks this by lacking real transcript distribution variance and turn-length variability.

**Critical Gap:** No P1 gate validates that retrieved chunks fit the 8k budget while maintaining P@5 ≥ 60%. You must inject a sub-50ms cross-encoder or learned ranker into P1, or formally lower P@5 to ≥45% and define acceptable `insufficient_context` failure rates. Without this, M9/M10 will pass isolated benchmarks but collapse under production multi-session loads.

VERDICT: BLOCK