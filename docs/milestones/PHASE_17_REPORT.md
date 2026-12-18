# Phase 17 · Production MLOps and observability

Branch codex/phase-17-observability · implementation 72355886f20463b1c4041dafa7f0e41aa36bbfa5 · base 2f7c5b0

**Local synthetic acceptance 9/9 (100/100 checklist only). Production release blocked.** Objective was to observe the existing Prefect and MLflow lifecycle, guard promotion, recover from failures and distinguish drift from measured degradation.

Added telemetry snapshots, a candidate dispatcher, systemd timer and service, eight dashboards, datasource provisioning, ten alert rules, Alertmanager configuration, a controlled rule test, [operations guide](../operations/PHASE_17.md) and tests. Updated API request and forecast metrics, release control and rollback handling, registry comparison metadata, performance and drift reports, Compose, nightly backup marker and the rollback drill.

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Metrics | Scrape under failure | DB unavailable gauge and performance snapshot, bounded labels | test_phase17 and test_phase07 | PASS
Dashboard persistence | Same UIDs after recreation | Eight new dashboards and original dashboard on both provisioning cycles | Grafana API search on drill17-918aa2 | PASS
Drift | Controlled shift detected | Synthetic shift, stable PSI and insufficient sample cases exercised | test_phase07 and test_phase17 | PASS
Alert | Delay then fire | Disk ratio 0.95 inactive at minute one and firing by minute three | promtool test rules, amtool check-config | PASS
Promotion | Authorized switch | Administrator activated version 2, alias and cache matched | test_rollback_drill | PASS
Rollback | Restore active model and audit | Version 1 restored and predictions matched in 0.7236903 s | Timed isolated pytest rerun | PASS
Workflow recovery | Recover interruptions | Retry succeeded and killed worker reconciled with loadable champion | test_pipelines | PASS
Backup recovery | Procedure documented | Encrypted snapshot recovery steps and prior isolated drill | [Phase 16](PHASE_16_REPORT.md) | PASS
Delayed outcomes | Exclude missing and future labels | One scored, one missing and one pending in three-row fixture | test_phase17 | PASS

## Execution and limitations

33 pipeline, deployment and rollback tests passed. A 38-test monitoring, performance, security and registry run passed after correcting missing engine handling. Four additional Phase 17 cases passed in subsequent runs. Final overlapping 18-test rerun passed. No skips reported in these groups. Ruff passed and mypy checked 158 files. Full coverage, remote CI, live notifications and systemd scheduling were not measured. No real M5, cloud changes or paid infrastructure. The rollback timer includes API rollback, independent alias lookup, cache and prediction comparison and audit verification. It excludes training. Both registry versions referenced the same naive artifact. The local API test used TestClient. Secure candidate checks were tested separately with a mocked registry.

Grafana initially refused a request during startup. A repeat with 45 seconds for startup verified both cycles. Extra metric panels were added afterward without changing dashboard UIDs. The disposable Prefect SQLite server logged duplicate task-state timestamp errors despite passing assertions. Retest with persistent PostgreSQL. Storage loss and missing files were simulated at the download boundary. Checksum, schema, failed promotion, invalid input and worker recovery have local regression coverage. No actual production outage was induced.

Remaining work includes independent holdout and test attestation, monitoring of individual external worker processes, multi-writer consistency, a live scheduled run with authorized data, webhook delivery and calibration against actual outcomes. Simulation returns and real stockouts are not inferred from inventory thresholds. Keep Phase 15 security and Phase 16 deployment blockers open.
