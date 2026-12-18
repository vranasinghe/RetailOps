# Inventory policy evaluation

The [run ledger](phase18_runs.jsonl) contains 264 distinct scenario, seed and window combinations, each with nine policies. Phase 20 checked key completeness, duplicate policies and recomputed relative total cost as 100 × (baseline − optimized) / baseline within each scenario. This checks pairing by identifiers. It cannot establish that actual supplier conditions follow the simulator.

| Scenario | Baseline | Baseline cost | Optimized cost | Reduction |
|---|---|---:|---:|---:|
| Normal | Deterministic | 1,238,816 | 781,120 | 36.95% |
| Normal | Probabilistic | 792,592 | 781,120 | 1.45% |
| Demand surge | Probabilistic | 1,625,834 | 1,658,034 | −1.98% |

Each row compares 24 paths. Costs are minor units. This narrows the Phase 19 wording. Neither normal-demand percentage is an average over all 2,376 records. The [paired study](BUSINESS_IMPACT_EVALUATION.md) reports a normal mean advantage of 19,070.67 against deterministic ordering with a 95% interval of 17,882.6–20,423.1. That interval cannot be transferred to probabilistic ordering.

The deterministic policy omits review-period coverage. Terminal credit, one series per run and simulated lead times limit external validity. Under capacity limits the event metric worsened by 1.02% despite lower cost. Pilot in shadow mode against actual orders with purchase receipts, lost sales estimates, service floors, waste and net costs before presenting ROI.
