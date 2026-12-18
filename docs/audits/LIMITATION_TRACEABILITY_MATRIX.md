# Phase 20 limitation traceability

Original issues and severity from revision 10124b4. Baseline locations, impact and original acceptance tests remain available via `git show 10124b4:docs/audits/LIMITATION_TRACEABILITY_MATRIX.md`. Verified means the specific local defect or measurement gap was addressed in the stated path. It does not imply production readiness. See [audit](FINAL_PROJECT_AUDIT.md) for commands and historical evidence. Model files below refer to docs/reports/phase12_synthetic.

ID|Original issue|Severity|Implemented fix|Files changed or implementation scope|Relevant test|Execution evidence|Remaining limitation|Status
---|---|---|---|---|---|---|---|---
L01|Empty M5 directory, only synthetic training|Critical|Fail-closed discovery and checksums|ml/ingestion/phase11.py|tests/test_phase11.py|Missing input test|Originals unavailable|BLOCKED
L02|15 series × 3 horizons, 45 points at one origin|High|Three folds and sealed 672 points|ml/forecasting/phase12|tests/test_phase12.py|metrics.json|Small synthetic panel|PARTIALLY FIXED
L03|13.2955% WAPE is synthetic|Informational|Separated smoke and benchmark populations|docs/reports/REAL_DATA_MODEL_BENCHMARK.md|tests/test_phase12.py|Phase 20 model check|Real score absent|PARTIALLY FIXED
L04|Optuna implemented and tested, no published M5 study|Medium|Persisted Optuna study|ml/forecasting/phase12|tests/test_phase12.py|trials.json, four complete|No M5 trials|PARTIALLY FIXED
L05|History required for lags|High|Group fallback|ml/forecasting/phase12|tests/test_phase12.py|Cold product MAE 7.2195|Weak unseen items|PARTIALLY FIXED
L06|TSB exists, real sparse cohort unscored|High|Sparse series baselines|ml/forecasting/phase12|tests/test_phase12.py|segments.csv, 504 intermittent points per candidate|No retail cohort|PARTIALLY FIXED
L07|Only 7/14/28 measured|Medium|Added 56 and 90 day slices|ml/forecasting/phase12|tests/test_phase12.py|experimental.csv|Development only|PARTIALLY FIXED
L08|Serving history ends before future events, origin price only|High|Temporal feature checks|ml/forecasting/phase12|tests/test_phase12.py|Temporal contract, Phase 11 future price test|No live event feed|PARTIALLY FIXED
L09|No universal output floor|High|Finite prediction guard|ml/forecasting/phase12|tests/test_phase12.py|Nonfinite and serving tests, zero clipped holdout points|Phase 12 path only|FIXED AND VERIFIED
L10|Six overlapping validation windows|High|Disjoint validation targets|ml/forecasting/phase12|tests/test_phase12.py|test_disjoint|Legacy experiments remain historical|FIXED AND VERIFIED
L11|Point predictions lack calibrated intervals|High|Quantile evaluation|ml/forecasting/phase12|tests/test_phase12.py|78.57% coverage|Lower tail distortion|PARTIALLY FIXED
L12|Constant rate times lead time|Critical|Daily window sum|apps/api/app/services/replenishment|tests/test_phase13.py|Manual reconciliation|Requires supplied forecasts|FIXED AND VERIFIED
L13|Fixed supplier lead time and safety stock|High|Variable delay buffers|apps/api/app/services/replenishment|tests/test_phase13.py|Closed form and empirical tests|Lead times assumed|PARTIALLY FIXED
L14|No open orders or commitments|High|Receipt and commitment accounting|apps/api/app/services/replenishment|tests/test_phase13.py|Late receipt and duplicate tests|Manual feeds|FIXED AND VERIFIED
L15|No budget, MOQ or capacity limits|High|Feasibility checks|apps/api/app/services/replenishment|tests/test_phase13.py|Infeasible and shared budget tests|Modelled constraints only|FIXED AND VERIFIED
L16|No expiration dates|High|FEFO and shelf cap|apps/api/app/services/replenishment|tests/test_phase13.py|Shelf limit test|Requires accurate lots|FIXED AND VERIFIED
L17|No holding or stockout cost objective|High|Cost search|apps/api/app/services/replenishment|tests/test_phase13.py|Independent enumeration test|Bounded search|FIXED AND VERIFIED
L18|No measured policy outcomes|Critical|Paired simulation|scripts/evaluate18.py|tests/test_phase18.py|Phase 20 totals and Phase 18 intervals|No observed savings|PARTIALLY FIXED
L19|Local only, cloud unverified|High|VM compose exercise|infrastructure/compose.vm.yaml|tests/test_phase16.py|Phase 16 local smoke|No cloud deployment|PARTIALLY FIXED
L20|Local volume, MinIO not wired|High|Object backup and recovery|infrastructure/recovery.py|tests/test_phase16.py|Phase 16 digest restored|Same host only|PARTIALLY FIXED
L21|Training libraries bundled, historical 4.6 GB|Medium|Isolated dependency install|infrastructure/docker/api.Dockerfile|tests/test_phase16.py|Phase 20 image 2127622404 bytes|Training stack retained|PARTIALLY FIXED
L22|No automated backups or verified recovery|Critical|Authenticated archives|infrastructure/recovery.py|tests/test_phase16.py|Phase 16 restore 58.844 s|Schedule and off-site recovery unverified|PARTIALLY FIXED
L23|Definitions only, persistence unverified|High|Provisioning and alert rules|ml/monitoring|tests/test_phase17.py|Phase 17 Grafana and promtool|No receiver proof|PARTIALLY FIXED
L24|Isolated registry drill exists, deployed recovery unverified|Medium|Registry rollback drill|apps/api/app/services/deployments.py|tests/test_rollback_drill.py|Phase 17 alias switch|Same artifact, isolated|PARTIALLY FIXED
L25|Ingestion only and no real lock evidence|High|Private DVC stage|phase11/dvc.yaml|tests/test_phase11.py|Phase 11 fixture only|Real lock and replay absent|BLOCKED
L26|Only health routes measured|High|Authenticated route load matrix|scripts/load_phase14.py|tests/test_phase14.py|Phase 20 JSON recheck|Saturation above ten clients|FIXED AND VERIFIED
L27|Historical dependency findings, exposure unresolved|Critical|Blocking scanner jobs|.github/workflows/ci.yml|tests/test_phase15.py|Run 50237283884 failed security|Unresolved critical package matches|NOT FIXED
L28|No matching run for baseline SHA|High|Pinned workflows|.github/workflows/ci.yml|tests/test_phase15.py|Exact revision query empty|Green run missing|BLOCKED
L29|Demo at 0002|High|Migrations and history routes|infrastructure/drill.py, apps/api/app/api/v1.py|tests/test_backend_deployments.py|Local migration and route tests|Original demo revision unconfirmed|PARTIALLY FIXED
L30|Sorted first IDs bias samples, no small/medium|Medium|Stratified profiles|ml/ingestion/phase11.py|tests/test_phase11.py|Profile size and future sales tests|New Phase 11 path only|FIXED AND VERIFIED
L31|Deployment listing claimed absent despite v1.py GET /deployments|Low|Corrected deployment listing|docs/API_DOCUMENTATION.md|tests/test_backend_deployments.py|History tests and schema comparison|Access requires session|FIXED AND VERIFIED
