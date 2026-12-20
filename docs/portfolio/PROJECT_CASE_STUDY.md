# From sales forecasts to inventory decisions

A retailer must place orders before demand and delivery dates are known. A forecast that ignores open orders or shelf life can create waste even when the average error is small.

RetailOps evaluates daily forecasts on time-ordered windows. The replenishment engine accounts for receipts, commitments, lead-time variation, expiry, pack sizes and shared budgets. An operator reviews the plan. The [demo](../DEMO_SCRIPT.md) separates historical replay from live point forecasts.

The [simulation](../reports/FINAL_BUSINESS_EVALUATION.md) changed the interpretation of the result. Under normal synthetic demand the optimized policy cut cost by 36.95% against a simple lead-time rule. Against probabilistic ordering the advantage fell to 1.45% and reversed under surge demand. A sensible pilot would compare both policies against actual purchasing decisions while logging shortages and spoilage.

The [engineering audit](../audits/FINAL_PROJECT_AUDIT.md) documents overload, security and recovery limits. The strongest evidence is a reproducible local decision process. Actual retailer savings and operational readiness remain unproven.