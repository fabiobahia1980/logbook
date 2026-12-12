The plan’s fatal flaw is decoupling memory acceptance from end-to-end QA/utility. Evidence proves 96.6% recall yields only 17–43% QA accuracy; retrieving verbatim chunks does not solve context overload or reasoning collapse. By gating memory shipment on M1–M10 (retrieval/assembly metrics) and deferring C1 (QA accuracy) to P2, you will ship a technically compliant system that remains functionally useless.

Critical gaps:
- **Missing utility gate:** M10 measures R@5/P@5/context budget, but verifies zero answer correctness. Passing M10 while failing real usage is inevitable without a `memory_and_agent` eval loop.
- **M9d training blind spot:** “Trained on dev split only” lacks split methodology, label source, or leakage controls. Feature-ranker overfitting will crater M9b precision on production traffic.
- **C1 decoupling:** Agent-layer prompt fixes cannot compensate for broken memory semantics. If C1 ≥50% relies on abstention hacks, the memory contract failed.

Fix: Hard-block memory shipment on C1. Replace M9/M10 metric gates with a unified `./eval --memory-and-agent --metrics answer_accuracy` where memory only ships if QA accuracy ≥ baseline + 15pp on frozen100. Optimizing for retrieval vanity metrics guarantees another demo-grade system.

VERDICT: BLOCK