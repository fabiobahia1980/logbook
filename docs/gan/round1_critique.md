The plan’s fatal flaw is the unmitigated gap between G1 (hit@5 ≥ 90%) and G2 (QA ≥ 60%). Evidence proves these are decoupled: 93% hit@5 currently yields only 17–43% QA. The plan treats G2 as a binary gate but provides zero diagnostics for this collapse. Retrieving verbatim chunks does not guarantee answerable context.

**Critical Gap: No context assembly or prompt-resilience validation.**
- **Token overflow & fragmentation:** The plan ignores how hits are stitched. If >5 hits average 2k tokens, prompts will truncate or hit LLM context limits. Missing `--max-context-tokens` and cross-hit dedup guarantees reasoning degradation regardless of hit@5.
- **Undefined G2 scope:** “MABench subset” is a vulnerability. Without a fixed, version-controlled 30-case stress set spanning multi-hop/negative prompts, you’ll either cherry-pick or fail generalization.
- **Hybrid weighting blind spot:** Vector/keyword balance isn’t verified. A single skewed weight buries the correct `session_id`, breaking G9 provenance and causal tracing.

**Required fix:** Instrument prompt construction logs (token count, hit overlap, source distribution). Run G2 on a locked 30-case stress set. If QA stays <50% despite G1 compliance, the architecture lacks grounded reasoning—not just index tuning. Ship condition remains invalid until context assembly is validated.

VERDICT: BLOCK