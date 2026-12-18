# Phase 12 · Forecasting and uncertainty · 2026-12-18

**CONDITIONAL PASS for offline engineering. Real-data gate BLOCKED.** Local branch codex/phase-12-forecasting-improvements. Base af5fc37769f67e3a6bb4048aefaee7a6c6e89e98. Tested implementation 7d86ea53dfb6d40b9c8ff650c77dd06d1e6d2e5c. Local checkpoint score 80/100. Ten points per row, with no credit for real-data evaluation or an untouched real holdout. This is not the Phase 20 release score.

## Plan and scope

The original 120-day synthetic smoke dataset could not provide independent tuning, selection, calibration and test windows at 28-day spacing. Retain its results and add a separate seeded 420-day engineering panel through the existing ingestion service. Keep the legacy feature contract and approval process. The new benchmark is offline with one CPU worker per model, a soft tuning deadline and a two-million-row planning cap. Measure memory and disk before scaling. Shared-product cold starts and zero-heavy demand can distort selection. Evaluate the policy and disclose uncertainty.

New code: configs/models/phase12.yaml, ml/forecasting/phase12/{__init__,benchmark,demand,design,experiment,fixture,models,replay,scores,tracking}.py, tests/test_phase12.py and scripts/verify_phase12.py. Modified ml/forecasting/boosters.py, ml/tracking/pyfunc.py and ml/serving/forecast.py to reject nonfinite forecasts and apply the nonnegative boundary. Serving now fits identifier codes only on observations through the origin. No route, migration, visual design or alias change.

Documentation: [method](../ml/FORECASTING_METHODOLOGY.md), [features](../ml/FEATURE_ENGINEERING.md), [policy](../ml/MODEL_SELECTION_POLICY.md), [cold starts](../ml/COLD_START_STRATEGY.md), [uncertainty](../ml/PROBABILISTIC_FORECASTING.md), [benchmark](../reports/REAL_DATA_MODEL_BENCHMARK.md), [Optuna](../reports/OPTUNA_OPTIMIZATION_REPORT.md), this report and the reviewed [synthetic evidence index](../reports/phase12_synthetic/run_index.csv).

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Real execution | Authorized M5 version | No Phase 11 real pin. Refusal tested | test_no_m5_fallback | BLOCKED
Leakage | Features unchanged by future sales and prices | Labeled and unlabeled rows agree, windows disjoint | test_temporal_contract and test_unlabeled_inference | PASS
Baseline controls | Compare on identical dates | Seven simple and three global candidates | decision.json | PASS
Optimization | Actual trials and persistent history | Four complete, one pruned on synthetic inputs. Real study pending | trials.json, Optuna report | PASS for synthetic execution
Untouched real holdout | One locked real evaluation | Only synthetic target isolation and reproduction verified | metrics.json | BLOCKED
Nonnegative | Reject nonfinite, record clipping | Two experimental LightGBM points clipped, zero routed holdout points clipped | run_index.csv and tests | PASS
Cold start | Withhold entities and handle missing peers | Four cases with a large new-item error | cold.csv and benchmark | PASS for evaluation
Intermittency | Compare and route | Last value wins both sparse patterns on fixture | segments.csv | PASS
Uncertainty | Coverage, width, calibration, pinball and crossings | P10–P90 coverage 78.57%, width 4.83, zero crossings | metrics.json and quantiles_by_horizon.json | PASS for evaluation
Traceability | Recheck models and outputs | 63 finished MLflow entries, all native artifact or recipe hashes verified, all 672 forecasts reproduced | scripts/verify_phase12.py, checksums.json and run_index.csv | PASS locally

The frozen synthetic result is MAE 1.735862 units and WAPE 41.4682%. Negative bias and new-item MAE 7.2195 deserve review before any retail pilot. Real M5 tuning and official score verification remain open even though the synthetic optimization criterion was exercised.

## Verification log

Final runs used Python 3.12.13, coverage 7.10.7 from the isolated audit installation and the repository venv. Reproduction commands from the repository root with the venv active:

```powershell
$env:COVERAGE_FILE = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
python -m coverage run --source=ml.forecasting.phase12 -m ml.forecasting.phase12.benchmark --tune-only
python -m coverage run --append --source=ml.forecasting.phase12 -m ml.forecasting.phase12.benchmark
$search = 'data/mlflow/phase12/runs/053bf90ad65743a09166b4c8251382a4'
$bundle = 'data/mlflow/phase12/runs/88f7dd99d5874acd8c8f139ea37aa54e'
python -m coverage run --append --source=ml.forecasting.phase12 -m scripts.verify_phase12 $bundle $search
python -m coverage run --append --source=ml.forecasting.phase12 -m pytest -q tests/test_phase12.py --tb=short --disable-warnings
python -m coverage report
python -m pytest -q --disable-warnings --tb=short tests/test_baselines.py tests/test_tuning.py tests/test_forecasting.py tests/test_registry.py tests/test_phase06.py tests/test_rollback_drill.py
ruff check .
ruff format --check ml/forecasting/phase12 ml/forecasting/boosters.py ml/tracking/pyfunc.py ml/serving/forecast.py tests/test_phase12.py scripts/verify_phase12.py
mypy ml/forecasting/phase12 ml/forecasting/boosters.py ml/tracking/pyfunc.py ml/serving/forecast.py scripts/verify_phase12.py tests/test_phase12.py --follow-imports=silent
python scripts/scan_secrets.py
```

The IDs above refer to the measured local runs. Substitute fresh printed directories for a new reproduction. A reused study keeps its original trial run IDs. The verifier expects the original tuning ledger alongside the evaluation folder.

- Phase 12 tests: 18 passed, zero failed, zero skipped, 2 warnings in 17.23 s. Combined benchmark, verification and test statement coverage for the Phase 12 package: 572 statements, 32 missed, 94%. This is not isolated unit-test or repository coverage.
- Associated regression suites: 69 passed, zero failed, zero skipped, 34 warnings in 202.98 s. These ran before later offline-only additions. No full-repository pytest rerun.
- The recovery test initially failed because Optuna interpreted braces in Windows temporary paths as template syntax. Escaped the path and verified a deliberately failed trial, recovery, resumption and extension. Removed a deprecated pandas weekday accessor. Fixed fragmentation during hierarchical differencing.
- Ruff passed, 15 files formatted and 15 targeted files passed mypy with imported modules silent. The secret scan reported no high-confidence matches. No fresh container security audit. Existing vulnerabilities remain unresolved.
- The final metrics exactly matched the previous synthetic execution. Repeated runs are reproducibility checks, not independent holdouts. The final verifier matched point and quantile predictions at 1e-6 tolerance. Both pre-existing production-store aliases were still v3 in the local tracking database. Neither an operational deployment nor a real-world outcome was tested.

## Dependencies and remaining work

The working tree still contains prior uncommitted Phase 02 hardening work. In particular the benchmark relies on its ingestion, holdout and source-checking interfaces. The code SHA alone is insufficient for a fresh clone until those changes are integrated. The provenance snapshot lists the active ML source hashes. Synthetic summaries are versioned. Native model files, complete per-row output, checksums, databases and trial artifacts stay local. No public upload or production write occurred.

Next confirm authorized M5 storage, verify the untouched dates, prepare the Phase 11 panel without opening its final labels, and execute the documented real workflow. Verify WRMSSE against an independent implementation, inspect subgroup uncertainty, resource usage and cold-start quality. The offline expanded models require serving integration and explicit approval before promotion.
