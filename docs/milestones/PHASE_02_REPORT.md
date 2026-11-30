# Phase 02 report

**Phase:** 02 — Data engineering  
**Date:** 2026-11-30  
**Status:** CONDITIONAL PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The pipeline, validation, DVC stage, and synthetic tests are in place. The status is not a full PASS because the M5 files were not on this machine, and the acceptance rule says that blocked check prevents a full PASS. No M5 file was downloaded. No model was trained. Nothing was committed or pushed.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. No commit and no push. |
| Runtime | CPython 3.12.13 through `uv run` |
| Prior code | Phase 01 health API. Health tests still pass. |
| M5 files | A search of Downloads and Desktop found no `sales_train_evaluation.csv`. The workspace `data/` directory had only `.gitkeep` files before this phase. |

## 2. What was implemented

- Wide sales are melted to one row per item, store, and day. Calendar and weekly price are joined on validated keys. A price or calendar key that would multiply rows fails the run.
- Profiles `smoke`, `mvp`, `extended`, and `full` follow the dataset strategy. Selection keeps whole series. A short intersection raises `ProfileSelectionError` with the requested and found counts.
- Pandera 0.36.0 checks the observation schema. Separate rules cover negative sales, negative prices, duplicate keys, unmapped days, calendar order, store/state identity, and gap quarantine.
- SHA-256 checksums are stored on the version. The same bytes, profile, code version, and thresholds return the same dataset version.
- Trainable dates and the last 28 dates are written to different Parquet files. `load_training_frame` and `load_replay_frame` open only the trainable file. Replay refuses an as-of date on or after the holdout start.
- `FAIL` and `QUARANTINED` versions are refused by `require_training_allowed`.
- The catalog is SQLite at `data/catalog/datasets.sqlite` (ADR-0012). PostgreSQL is still not running.
- DVC 3.67.1 is initialized with `core.no_scm` and `core.analytics` false. `dvc.yaml` runs the synthetic smoke stage. Outputs under `data/` stay gitignored.
- Charts in `docs/eda/` were drawn from the synthetic Parquet, not from typed-in totals.

## 3. Commands and results

| Command | Exit | Observed result |
|---|---|---|
| `uv run ruff check .` | 0 | `All checks passed!` |
| `uv run ruff format --check .` | 0 | `57 files already formatted` |
| `uv run mypy` | 0 | `Success: no issues found in 23 source files` |
| `uv run pytest -q` | 0 | `27 passed in 6.01s` |
| `uv run dvc repro` | 0 | Stage `ingest_smoke` completed and wrote `dvc.lock` |

Pytest count: **27 passed, 0 failed, 0 skipped**. That includes the 6 Phase 01 health tests. No model metric and no Locust run. Benchmark count: 0.

`dvc repro` printed this outcome for the synthetic smoke fixture (not M5):

| Field | Measured value |
|---|---|
| `outcome` | `PASS` |
| `dataset_version` | `b3e3c82959344c99` |
| `row_count` | 1800 |
| `series_count` | 15 |
| `training_row_count` | 1380 |
| `locked_row_count` | 420 |
| `date_min` | 2011-01-29 |
| `date_max` | 2011-05-28 |
| `holdout_start` | 2011-05-01 |
| `zero_sales_count` | 293 |
| `missing_price_count` | 7 |
| `duplicate_key_count` | 0 |
| `negative_sales_count` | 0 |
| `duration_seconds` | 0.094759 |
| sales SHA-256 | `2fa8bb00a3e83b382d413e209942ff61b4e6da38cd9c70417b2c6afb78fdcd8f` |
| calendar SHA-256 | `17617e9483a3a5d1786f27a24aeaab2b9063bb392eed108239360dd629aff560` |
| prices SHA-256 | `887aadb7d7b7be8b9b809b69add9fd1a5b9605dd08b9e59eac53c2bc7a310dce` |

The same run's license note is the synthetic-fixture note. `docs/eda/summary.json` records the same row counts and the chart files `daily_unit_sales.png` and `zero_and_missing_price.png`.

## 4. Acceptance criteria

| ID | Level | Result | Evidence |
|---|---|---|---|
| M02-01 | M | Pass | `test_smoke_ingest_is_idempotent_and_keeps_raw_bytes` and `test_failed_ingest_is_still_idempotent`. Catalog count stays 1. |
| M02-02 | M | Pass | Negative sales, duplicate series, duplicate prices, and a missing calendar day return `FAIL` or, for gaps, `QUARANTINED`. `require_training_allowed` raises. |
| M02-03 | M | Pass | `FOODS_001` / `d_1` stays 0. The omitted price week stays null. Missing-price count on the smoke run is 7. |
| M02-04 | M | Pass | `test_path_traversal_is_rejected` rejects `..` and an absolute path outside the root. |
| M02-05 | M | Blocked | No operator-supplied M5 files. No real M5 row counts are reported. Synthetic tests passed. This row prevents a full PASS. |
| M02-06 | M | Pass | The idempotency test compares SHA-256 of the raw files before and after ingest. |
| M02-07 | S | Pass | `dvc init --no-scm`, `dvc.yaml`, `dvc.lock`, analytics disabled. `dvc repro` succeeded. Parquet and the SQLite catalog are gitignored. `dvc push` was not run. |

Mandatory rows fully passed: 5. Mandatory row blocked: 1. Should row passed: 1.

## 5. Security and leakage

| Topic | Result |
|---|---|
| Raw files | Read and hashed. The pipeline does not rewrite them. |
| Holdout | Last 28 dates go to `locked_holdout.parquet`. Training and replay do not open that path. A replay as-of on the holdout start raises `TrainingRefused`. |
| Paths | Inputs must resolve inside the data root. |
| Secrets | No Kaggle token was added. DVC analytics is off. |
| Statistics | Figures in this report come from the synthetic run above. They are not M5 measurements. |

## 6. Unresolved items

- M5 chronology in the dataset strategy is still unverified against a local `calendar.csv` (R-05, R-06).
- The catalog is SQLite, not PostgreSQL (ADR-0012).
- The workspace is still under OneDrive (R-01) and is not a Git repository.
- `dvc push` has no remote and was not authorized.

## 7. Files

New behavior lives in `ml/ingestion/`, `ml/training_gate.py`, `tests/test_ingestion.py`, `tests/test_profiles.py`, `params.yaml`, `dvc.yaml`, `dvc.lock`, `docs/DATA_DICTIONARY.md`, `docs/adr/ADR-0012-sqlite-dataset-catalog.md`, and `docs/eda/`. `pyproject.toml` and `uv.lock` now include pandas 3.1.1, Pandera 0.36.0, PyArrow 26.0.1, NumPy 2.5.5, DVC 3.67.1, and Matplotlib 3.11.2. LightGBM, XGBoost, MLflow, and Prefect are not dependencies.

## 8. Recommendation

Stop. A full PASS needs an authorized local copy of `sales_train_evaluation.csv` or `sales_train_validation.csv`, plus `calendar.csv` and `sell_prices.csv`, placed inside the data root by the operator after they accept the current Kaggle rules. The next command is then `ingest` with those paths, `--source m5`, and a license note. Do not train models and do not commit until that is requested.

## 9. Final status

**CONDITIONAL PASS**

The synthetic data-engineering contract passes, including 27 pytest passes and a successful `dvc repro`. M02-05 is blocked without the operator's M5 files, so this phase is not a full PASS.
