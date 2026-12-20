# Phase 00 • Local baseline • 2026-12-18

Source feat/phase02-data-hardening at 062de40af695bf53470505b5394274ae1b05ab36. Audit branch codex/phase-00-baseline. Git status showed 37 entries including existing untracked M5 tests, access/locking modules, local pipeline and documentation. The SHA alone does not include these changes. No user files staged. No remote changes. Scope includes local evidence, not a certification.

## Environment and inspection

- Python 3.12.13, FastAPI 0.150.0, pandas 3.1.1, PyArrow 26.0.1, LightGBM 4.7.0, XGBoost 3.4.1, Prefect 3.9.5, MLflow 3.18.0, DVC 3.67.1, Optuna 5.1.0, pytest 9.2.0 via importlib.metadata. Node 24.16.0, Next 16.4.6 and React 19.3.0 declared, Vitest 3.2.4 observed. Coverage absent in venv, isolated coverage 7.10.7 installed for measurement.
- README, ADR-0007, milestone 03/09/10, limitations and prior 78/100 scorecard are historical. API v1 now lists deployments, supports rollback and orchestration. Console includes deployments and monitoring. Review app services, ORM and Alembic together. Read-only SQLite query SELECT * FROM alembic_version on data/phase10-demo.sqlite returned 0002 vs head 0003. No production PostgreSQL revision verified. No migration applied.
- SELECT * FROM registered_model_aliases in data/mlflow/tracking.sqlite shows retailops-demand champion and challenger both v3. Local model.txt present under tracking artifacts and models/phase03 and phase04. No deployment mutation. Temporary MLflow rollback drill exists. Prefect flows and local pipeline store exist, live scheduler unverified.
- data/raw/m5 exists but is empty. configs/m5.local.yaml now exists (smoke). No RETAILOPS_M5_DIR override observed. No private acceptance inferred. data/processed contains b3e3c82959344c99 only. Root dvc.yaml and dvc.lock cover synthetic ingestion. Local real_m5/dvc.yaml handles only ingestion. SHA checks, Parquet, holdout locks and source checks are present in the working tree.
- Origin features and leakage tests exist. Validation uses spaced origins. No real Optuna results located. TSB, weekday and moving average baselines already exist. Inventory decide remains a rate-based heuristic. See [matrix](LIMITATION_TRACEABILITY_MATRIX.md) and [roadmap](../planning/PRODUCTION_UPGRADE_ROADMAP.md).
- Reviewed Compose services, .env.example keys, image definitions, CI and container workflows. docker image ls failed because dockerDesktopLinuxEngine was unavailable. Historical API size about 4.6 GB, other current sizes unknown. Prior Phase 09 Locust, five users for 30 s on health only, p50/95/99 3/5/8 ms. No new load result.
- Phase 09 security report records diskcache 5.6.3 PYSEC-2026-2447 (same version installed), three npm findings and web image findings. No fresh vulnerability scan or exploitability assessment. GitHub Actions API returned empty push and pull_request run lists for the inspected SHA. Other revisions may have runs.
- Commands from repository root use .venv/Scripts/python. pytest --collect-only -q collected 295. scripts/scan_secrets.py printed “secret scan: no high-confidence credential patterns”. In apps/web, npm.cmd test returned 12 passed. npm run typecheck is absent. Local next typegen generated types and tsc --noEmit --pretty false emitted no diagnostics. playwright test --list found two, not executed because the configured server deletes pre-existing e2e files.

## Phase 11 plan before coding

Keep legacy profiles. Add historical strata and explicit validation in ml/ingestion, a local DVC path from input to report, source pinning, profile and leakage regression tests, and English data docs. Do not copy raw inputs into Git. Verify missing-file refusal first and use synthetic fixtures only for code tests. The seven real gates remain mandatory. See roadmap for resource and acceptance plan.

## Verification supplement after the initial checkpoint

All 295 original tests were collected before adding Phase 11 tests. The uninstrumented and coverage runs both reported 281 passed, 2 failed, 9 errors and 3 skipped. The uninstrumented run took 716.78 s. The measured run took 827.75 s and reported 5,458 statements, 1,216 missed (78%). Coverage excludes subprocess work. Prefect also reported a temporary cleanup error in the sandbox.

The nine Prefect harness errors, launched validation failure and Windows symlink permission failure were rerun with local process and junction access, loopback proxy bypass and Prefect server analytics disabled. Result: 11 passed, 51 warnings in 151.93 s. Evidence across the two environments covers 292 distinct passing tests. No single clean full-suite result is claimed. Two M5 ingestion tests and a real configuration test still require data. The isolated MLflow rollback drill and Optuna trial tests passed. Neither establishes deployed rollback or real M5 tuning.

Reproduction in PowerShell with the project environment active and coverage 7.10.7 available separately. Use a unique temporary coverage file.

```powershell
python -m pytest -q -ra --tb=short
$env:COVERAGE_FILE = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
python -m coverage run --source=ml,pipelines,apps/api/app -m pytest -q -ra --tb=short
python -m coverage report
$env:PREFECT_SERVER_ANALYTICS_ENABLED = 'false'
$env:NO_PROXY = '127.0.0.1,localhost'
python -m pytest -q -ra --tb=short --disable-warnings tests/test_pipelines.py tests/test_backend_deployments.py::test_a_launched_validation_flow_completes tests/test_m5_sources.py::test_symlink_escape_rejected
```
