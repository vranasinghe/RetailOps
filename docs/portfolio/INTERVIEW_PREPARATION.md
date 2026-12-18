# Interview preparation

**How did you challenge leakage?** Explain the origin cutoff, the future-price and future-sales perturbation tests and disjoint target dates. A real feed still needs publication timestamps.

**Why avoid a single accuracy headline?** The 45-point smoke run and 672-point routed holdout have different populations. Quote MAE 1.736 and WAPE 41.47% only for the latter. Discuss the [weak new-product result](../reports/FINAL_MODEL_EVALUATION.md).

**What did Optuna prove?** A seeded five-trial study persisted four completed trials and one pruned trial. The small validation advantage needs replication.

**Where could the policy lose money?** Under surge demand simulated cost exceeded probabilistic ordering by 1.98%. Explain review-period coverage, service levels and optimistic terminal credit.

**What broke under load?** At 25 clients three latency targets failed. At 50 and 100 refreshed inference returned errors. Discuss profiling contention and validating queue recovery.

**What does rollback prove?** An isolated registry changed aliases and restored predictions. The versions shared an artifact. Demonstrate two distinct artifacts before claiming fleet recovery.

**Would you release today?** No. Walk through the [release checklist](../operations/PRODUCTION_READINESS_CHECKLIST.md), starting with unresolved security checks and exact-revision CI.
