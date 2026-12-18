# When does a better forecast improve a purchase decision?

A planner facing uncertain deliveries can reduce stockouts by ordering more. The trade-off appears in holding cost and excess stock. RetailOps separates evaluation of the forecast from evaluation of the order.

## Evidence

Experiment | Observed result | Interpretation
---|---|---
[Phase 12](reports/phase12_synthetic/metrics.json) | 672 synthetic holdout observations, MAE 1.736 units and WAPE 41.47% | A harder synthetic task than the early smoke benchmark. Different panels prevent a direct ranking.
[Phase 18](reports/BUSINESS_IMPACT_EVALUATION.md) | In normal demand, cost fell from 516.17 to 325.47 assumed units against the fixed rule. Holding cost rose from 10.38 to 45.13. | The chosen comparison and cost weights materially affect the result.
[Phase 16](milestones/PHASE_16_REPORT.md) | Isolated restore through prediction took 58.844 seconds. | Three synthetic training points and cached local images. Full host replacement remains untested.
[Phase 17](milestones/PHASE_17_REPORT.md) | Nine dashboards including the original survived container recreation. | Provisioning was verified locally. External alert delivery remains off.

Use paired demand and delay paths to control variation between policies. Against probabilistic ordering the optimized policy cost 1.98% more during a surge. Under intermittent demand the paired interval against the fixed rule included zero. These findings argue for validating the baseline with buyers before applying the policy.

A pilot would need actual lead records, purchasing constraints, stock availability and prospective service and margin observations. Real M5 historical sales alone cannot supply those outcomes.