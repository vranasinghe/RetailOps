# Baseline limitation traceability

2026-12-18 • See BASELINE_AUDIT.md for revision and execution scope. Each row links an observed technical cause to its consequence and required verification. Related requirements share a row. Open until the indicated check succeeds in the stated environment.

ID | Severity | Phase | File and location | Root cause and technical effect | Business impact | Remediation and acceptance test
---|---|---|---|---|---|---
L01|Critical|11|ml/ingestion/m5.py discover_m5_files|Empty M5 directory, only synthetic training|Unknown retail performance|Ingest authorized originals and replay checksums with DVC
L02|High|12|models/phase03/metrics.json holdout|15 series × 3 horizons, 45 points at one origin|Fragile generalization|Report full panel counts and errors by store on sealed dates
L03|Informational|12|docs/milestones/PHASE_03_REPORT.md holdout|13.2955% WAPE is synthetic|Misleading benchmark if reused|Publish separate labeled real and synthetic scorecards and verify denominators
L04|Medium|12|ml/forecasting/tuning.py study|Optuna implemented and tested, no published M5 study|Uncertain model choice|Persist seeded trials, compare against untuned validation
L05|High|12|ml/forecasting/features.py history_features|History required for lags|New items lack reliable forecasts|Backtest category fallback with entire items withheld
L06|High|12|ml/forecasting/baselines.py tsb_predict|TSB exists, real sparse cohort unscored|Slow sellers may be overstocked|Compare TSB and seasonal errors for intermittent series
L07|Medium|12|configs/models/phase03.yaml horizons|Only 7/14/28 measured|Other replenishment intervals unsupported by evidence|Evaluate each configured horizon against seasonal naive
L08|High|12|ml/forecasting/features.py calendar_lookup|Serving history ends before future events, origin price only|Missed promotions|Test known event feed and invariance to unreleased price changes
L09|High|12|ml/forecasting/boosters.py prediction|No universal output floor|Impossible orders|Assert finite nonnegative predictions in backtest and serving
L10|High|12|ml/forecasting/splits.py folds|Six overlapping validation windows|Correlated estimates|Assert disjoint target dates across folds
L11|High|12|ml/forecasting/train.py finish_selected|Point predictions lack calibrated intervals|Unknown shortage risk|Measure quantile loss and empirical interval coverage
L12|Critical|13|apps/api/app/services/inventory.py decide|Constant rate times lead time|Peak demand missed|Compare summed daily demand and baseline against hand calculations
L13|High|13|apps/api/app/services/inventory.py decide|Fixed supplier lead time and safety stock|Late deliveries cause shortages|Simulate lead-time variation and assert uncertainty changes stock buffers
L14|High|13|apps/api/app/services/inventory.py decide|No open orders or commitments|Duplicate purchases|Test inventory position with partial receipts and backorders
L15|High|13|apps/api/app/services/inventory.py decide|No budget, MOQ or capacity limits|Infeasible purchases|Enforce all three and test conflicts return infeasible
L16|High|13|apps/api/app/services/inventory.py decide|No expiration dates|Spoilage|Test dated lots and shelf-life order cap
L17|High|13|apps/api/app/services/inventory.py decide|No holding or stockout cost objective|Unpriced tradeoffs|Compare economic policy against enumerated small cases
L18|Critical|18|docs/LIMITATIONS.md Data|No measured policy outcomes|Savings unknown|Replay identical demand with paired seeds and confidence intervals
L19|High|16|infrastructure/compose.yaml services|Local only, cloud unverified|No staging assurance|Smoke test isolated staging and record deployment scope
L20|High|16|infrastructure/compose.tracking.yaml mlflow-artifacts|Local volume, MinIO not wired|Model loss on host failure|Restore artifact from private bucket and compare hashes
L21|Medium|16|infrastructure/docker/api.Dockerfile runtime|Training libraries bundled, historical 4.6 GB|Slow delivery|Split dependencies and measure rebuilt size plus inference parity
L22|Critical|16|infrastructure/compose.yaml postgres|No automated backups or verified recovery|Data loss|Schedule backups and restore into empty instance with measured RPO/RTO
L23|High|17|infrastructure/compose.yaml prometheus/grafana|Definitions only, persistence unverified|Invisible failures|Restart stack, verify retained samples and test alert delivery
L24|Medium|17|tests/test_rollback_drill.py test_activate_then_roll_back_on_a_real_registry|Isolated registry drill exists, deployed recovery unverified|Release recovery uncertain|Rehearse staging rollback and compare alias and predictions
L25|High|11|real_m5/dvc.yaml ingest_m5|Ingestion only and no real lock evidence|Cannot reproduce model|Reproduce through metrics twice in private workspace
L26|High|14|tests/perf/locustfile.py health|Only health routes measured|Inference capacity unknown|Load authorized forecast requests and report percentiles, RSS and errors
L27|Critical|15|docs/audits/PHASE_09_SECURITY.md Scans|Historical dependency findings, exposure unresolved|Release risk|Rescan dependencies and images, block exploitable critical findings
L28|High|15|.github/workflows/ci.yml checks|No matching run for baseline SHA|Remote regressions uncertain|Require successful remote checks for candidate SHA
L29|High|16|apps/api/alembic/versions/0003_deployment_rollback_and_pipeline_key.py revision|Demo at 0002|Deployment routes may fail|Migrate disposable copy to 0003 and exercise endpoints
L30|Medium|11|ml/ingestion/profiles.py select_sales|Sorted first IDs bias samples, no small/medium|Skewed experiments|Stratify historical demand and assert exact sample sizes and holdout independence
L31|Low|19|docs/LIMITATIONS.md Registry|Deployment listing claimed absent despite v1.py GET /deployments|Operator confusion|Verify API documentation against route tests
