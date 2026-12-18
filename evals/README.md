# Veritas Quantitative Evaluation Suite (`evals/`)

Automated benchmark harness measuring epistemic conflict detection accuracy, provenance grounding precision, and pairwise similarity pruning efficiency.

## Tracked Metrics (Phase 4)

- **Conflict Detection Recall & F1:** Precision/recall across `CONTRADICTS`, `SUPERSEDES`, and `SUPPORTS` labels against synthetic multi-document ground truth.
- **Citation Grounding Precision:** Percentage of synthesized verdict assertions backed by verified verbatim source spans ($\ge 0.90$ match).
- **Pairwise Pruning Efficiency:** Percentage of $O(N^2)$ candidate claim pairs deterministically pruned via local ONNX cosine similarity prior to LLM adjudication.
- **Latency & Cost Telemetry:** End-to-end p50 / p95 query latency (`ms`) and prompt/completion token consumption per query.
