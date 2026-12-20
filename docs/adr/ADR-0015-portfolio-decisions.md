# ADR 0015 - System decisions for the local demonstration

Accepted for the synthetic demonstration. Consolidates earlier phase decisions. The VM overlay is optional. See [engineering review](../portfolio/ARCHITECTURE_REVIEW.md) for remaining risks.

Decision | Choice and rationale | Alternative and cost
---|---|---
Forecast scope | Global boosted models pool examples across stores and products. Per-series baselines remain comparison points. | A separate estimator per item can specialize but has little evidence for sparse items.
Selection | Compare chronological validation folds, then evaluate the frozen policy. Separate tuning, calibration and final scoring in Phase 12. | Selecting the best test score biases reported performance.
Storage | Preserve raw checksums and split trainable and holdout Parquet with a catalog. | Re-reading wide CSV saves preprocessing but increases repeated parsing and leakage exposure.
MLflow | Use local artifacts for development and the S3 proxy in isolated VM exercises. Verify digests before loading. | A shared host directory is simpler but couples workers to the same filesystem.
Approval | Keep challenger evaluation and administrator activation separate. Retain previous version for rollback. | Automatic promotion shortens response time but drift alone cannot establish quality.
Inventory | Search feasible packs against cost scenarios and preserve reviewer decisions. | A fixed buffer is explainable but ignores uncertain lead times and spoilage.
Execution | Durable batches for panels, bounded synchronous scoring for one series. | A synchronous panel request consumes an API worker and makes restart recovery hard.
Hosting | Use a single Compose host for isolated drills with private service networking. | Multiple replicas require coordination and external durable state. The current design accepts host downtime.
Identity | Server sessions, secure cookie settings, CSRF and role checks suit a same-origin console. | Federated identity adds integration work but would centralize enterprise account lifecycle.
Observability | Use bounded Prometheus labels, provisioned dashboards and report storage for individual investigations. | Per-product labels are convenient but multiply series and infrastructure cost.