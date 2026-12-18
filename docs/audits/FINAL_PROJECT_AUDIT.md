# Final independent project audit

**Production release FAIL · 63/100 · Level 3 — Reproducible ML engineering project**

Reviewed revision 10124b43ce7fcd41dafe970de88df605438e9e6e on a shared working tree. This is a reviewer reassessment of existing evidence, without external certification. Prior local checklist scores do not carry forward. The [scorecard](FINAL_SCORECARD.md) assigns marks by evidence. The [matrix](LIMITATION_TRACEABILITY_MATRIX.md) retains all 31 original issues and their severity.

The critical security gate remains unresolved. Real M5 evaluation, verified candidate CI and operational recovery are absent. A local demo is defensible. Do not release to production. Level 3 reflects repeatable synthetic fixtures and recorded experiments. Level 4 needs real-data validation, Level 5 adds verified staging and Level 6 requires operational evidence.

## Verification register

Fresh means exercised in this audit. Historical means reviewed recorded results without repeating the original experiment. Test names below refer to the tests directory.

| Verification | Evidence and finding | Boundary |
|---|---|---|
| Real ingestion, validation and versioning | Fresh test_phase11 covers schema rejection, pinning, profile sizes and future-sales invariance. [Prior DVC fixture](../milestones/PHASE_11_REPORT.md) | Real ingest and independent lock replay blocked |
| Features, leakage and temporal backtesting | Fresh test_phase12 temporal contract and disjoint windows, test_phase11 future price check | No real publication-time audit |
| Baselines, Optuna, intermittent demand and cold starts | Fresh tuning and recovery tests, four completed trials and one pruned in saved study. [Comparisons](../reports/FINAL_MODEL_EVALUATION.md) | Historical panel, weak new-product fallback |
| Non-negative predictions and probabilistic evaluation | Fresh serving guards and quantile rearrangement, saved coverage checked at 78.57% | No live interval guarantees |
| Position, safety stock and replenishment constraints | Fresh test_phase13 reconciliation, receipt timing, delay, shelf life, shared budget and enumeration cases | No live supplier feed |
| Business simulation | Recomputed [paired costs](../reports/FINAL_BUSINESS_EVALUATION.md) from saved records. Corrected Phase 19 denominator | Synthetic only |
| API reliability and database integrity | Fresh role, rollback, deployment history and migration tests. Rechecked [load matrix](../reports/FINAL_PERFORMANCE_BENCHMARK.md) | Latency targets fail at 25 clients |
| Security and remote CI | [Security report](../reports/FINAL_SECURITY_REPORT.md). Exact SHA query returned no runs. Prior a4fd3ee run had successful Python, frontend and synthetic jobs but failed security | Release blocker |
| Docker build and deployment verification | Fresh local build and isolated schema import. Historical [VM smoke](../reports/FINAL_DEPLOYMENT_REPORT.md) | No deployed candidate |
| Artifact storage and backup restoration | Fresh authenticated archive and retention tests. Prior same-host restore took 58.844 s | No off-host rehearsal |
| Registry, promotion and rollback | Fresh real MLflow alias drill and rejection tests. Prior timed rollback used one shared artifact | Distinct model and worker convergence open |
| Monitoring, drift and alerting | Fresh phase07 and phase17 shift, pending actual and acknowledgement tests. [Historical rule drill](../milestones/PHASE_17_REPORT.md) | External delivery unverified |
| Frontend functionality | Fresh Vitest 15/15. [Prior Playwright](../milestones/PHASE_19_REPORT.md) 8/8 across mobile and desktop | No deployed browser verification |
| Documentation accuracy | Fresh schema parity and Phase 20 accounting tests. Corrected normal-demand scope | Historical reports remain scoped to original revisions |

## Reproduction log

Use the locked Windows environment from the repository root. The following commands summarize the executed checks. The initial two pytest selections failed before collection due to a literal wildcard and a missing filename suffix. The expanded selection below ran 183 tests.

```powershell
.venv\Scripts\python -m pytest -q -m "not real_m5" tests/test_phase10_demo.py tests/test_phase11.py tests/test_phase12.py tests/test_phase13.py tests/test_phase14.py tests/test_phase15.py tests/test_phase16.py tests/test_phase17.py tests/test_phase18.py tests/test_phase19.py tests/test_phase07.py tests/test_backend_deployments.py tests/test_rollback_drill.py tests/test_tuning.py tests/test_profiles.py tests/test_baselines.py --disable-warnings -ra
.venv\Scripts\python scripts/check_phase14.py docs/reports/PHASE_14_VALIDATION.json docs/reports/PHASE_14_CONFIRMATION.json
.venv\Scripts\python scripts/scan_secrets.py
.venv\Scripts\ruff check tests/test_phase20.py tests/test_backend_deployments.py
.venv\Scripts\mypy tests/test_phase20.py tests/test_backend_deployments.py
Push-Location apps/web
npm test -- --run
Pop-Location
gh run list --commit 10124b43ce7fcd41dafe970de88df605438e9e6e --json headSha,conclusion,url
gh run view 50237283884 --json jobs --jq '.jobs[] | [.name,.conclusion]'
docker build -f infrastructure/docker/api.Dockerfile -t retailops-api:audit20 .
docker image inspect retailops-api:audit20 --format '{{.Id}} {{.Size}} {{.Config.User}}'
docker run --rm --network none --entrypoint python retailops-api:audit20 -c "from app.main import app; print(len(app.openapi()['paths']))"
.venv\Scripts\python -m pytest -q tests/test_backend_deployments.py tests/test_phase20.py --disable-warnings --tb=short
```

Initial Python run returned 182 passed, 1 failed, 29 warnings in 328.36 s. The validation launcher stayed running after Prefect failed to open SQLite. A separate isolated-home retry outside the sandbox passed in 26.90 s. The test now isolates Prefect state and clears inherited connection overrides. See [phase report](../milestones/PHASE_20_REPORT.md) for final retest results. Ruff and mypy passed on both changed Python files. The secret scan found no high-confidence credential patterns. Load checks returned no failures at 1 and 10 clients and failures at 25, 50 and 100. The built image imported 41 paths.

## Release sequence

Follow the [readiness checklist](../operations/PRODUCTION_READINESS_CHECKLIST.md). Prioritize current dependency and image scans, CI and isolated recovery in parallel with private data authorization. Retain the [case study](../portfolio/PROJECT_CASE_STUDY.md) and [interview guide](../portfolio/INTERVIEW_PREPARATION.md) as synthetic demonstrations only.
