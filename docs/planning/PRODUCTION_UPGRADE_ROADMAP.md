# Production upgrade checkpoints

Use one codex/phase-N branch per checkpoint, explicit local commits and gated reviews. Preserve existing uncommitted work. See the baseline matrix for causes and checks. No production writes, public data uploads or paid provisioning. Resource figures below are planning allowances, not measurements.

Phase | Change area and approach | Risk and resource plan | Required evidence before acceptance
---|---|---|---
00 | Inventory repository, tests and local stores read-only | Dirty checkout, local CPU and temporary coverage | Record revisions, versions, gaps, test counts and ownership
11 | Extend ml/ingestion and real_m5 using stratified samples, guarded training and separate restricted outputs | Sampling leakage, 30,490 × 1,941 rows at full scale. Start on CPU with smoke, measure RAM and disk before expanding | Validate authorized files, hash inputs, verify splits and isolation, run leakage tests and repeat DVC through evaluation
12 | ml/forecasting and configs/models, disjoint rolling origins, baselines, tree tuning, cold-start, sparse and hierarchical quantiles | CPU per trial × folds, reserve final holdout | Compare seeded studies, nonnegative outputs, cold and sparse cohorts, interval coverage, actual M5 holdout after selection
13 | Extend inventory service, API schemas and migrations, retain baseline and human approval | Simulated supplier assumptions, small CPU fixtures | Check policy feasibility, outstanding orders, uncertainty, perishability, cost and explanations against hand cases
14 | tests/perf, batch inference, SQL indexes and web rendering | Saturation, disposable load host and telemetry disk | Repeat realistic series and concurrency sweeps with latency, errors, throughput, RAM and regression comparisons
15 | Auth, dependency locks, Docker and Actions | Remediation regressions, isolated CI runners | Pass role and secret tests, scan images, resolve or block critical risk, verify remote builds on exact SHA
16 | infrastructure, separate environments, private MLflow store and database backups | Cost and data loss, reserve two copies and isolated restore target | Boot staging, verify credentials, restore and compare hashes, measure recovery, disclose cloud status
17 | pipelines, registry, alerts and Grafana | Unsafe promotion, separate registry and retained metrics volume | Drill retraining, approval, drift, restart, alerting, failure recovery and rollback with prediction parity
18 | Policy simulator and KPI views | Assumption bias, CPU per seed and scenario | Replay paired histories, stress constraints, verify KPI arithmetic and intervals, distinguish simulated from realized value
19 | API docs, tests, console accessibility, charts, ADRs and portfolio | UI regression, desktop and mobile browsers | Verify clean setup, API contract, role journeys, responsive and accessible views and evidence links
20 | Independent review of release SHA and matrix | Stale evidence, clean runner and private artifacts | Repeat checks and drills, score only measured results, publish evidence and explicit release decision

A blocked dependency remains open. Independent fixture work may continue. Never tune against the sealed holdout. Use separate experiment outputs and obtain authorization before external publication.

## Measurement contracts

- Phase 12 uses multiple expanding origins for 7/14/28 days. Keep 56/90 experimental. Report MAE, RMSE, WAPE, MASE, RMSSE, bias, quantile loss and coverage. Publish WRMSSE only with verified hierarchy and weights. Undefined denominators remain undefined. Archive seeds, training cutoffs, trials, weights and environment.
- Phase 14 records machine, payload, series count, cache state, version, duration and load. Provisional p95 limits in ms are 100 health, 250 cached retrieval, 1000 single forecast, 500 small recommendation and 500 batch submission. Require less than 1% errors at declared load. These are targets only.
- Phase 16 targets data age at recovery at most 24 hours and total recovery time at most four hours. Measure with an isolated restore.
- Phase 20 scores real data 10, forecasting 12, evaluation 12, inventory 10, lifecycle 12, engineering 8, performance 8, security 8, CI 5, infrastructure 5, monitoring and recovery 5, impact 3 and documentation 2. Require evidence per mark. A critical blocker overrides the total. Reserve operational validation for measured live operations.
