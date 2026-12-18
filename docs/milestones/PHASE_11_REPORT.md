# Phase 11 • Real-world data integration

**CONDITIONAL PASS for implementation. Real execution BLOCKED.** Local branch codex/phase-11-real-data-integration. Implementation ef206934fa9b96a7b9444fe33c2d5ee67da1f3ef, followed by extra negative tests and this report. Baseline bfed9082fbdfa658d70d3b965ce947af8732499b. Readiness score 50/100, with 10 points each for tested refusal, schema checks, deterministic profiles, leakage checks and synthetic DVC integration. Remaining 50 reserved for real source confirmation (10), validation and provenance (15), real preprocessing (10) and real reproduction (15). This is a local checkpoint rubric. It does not award any Phase 20 marks.

## Scope and implementation

Goal: prepare authorized M5 data for reproducible historical evaluation, retaining synthetic tests. Existing sorted profiles and the root DVC stage remain unchanged. New files:

- ml/ingestion/panel.py and phase11.py validate the source, sample deterministically and use the existing ingestion, catalog, holdout and training interfaces. All real profiles require the original 30,490 unique combinations of 3,049 items and 10 stores. Sales and price scans are chunked. A boolean series/week index checks prices without a full daily join. The selected extract alone is expanded.
- phase11/dvc.yaml and phase11/.gitignore isolate the two stages and private lock. configs/phase11.example.yaml has an intentionally invalid date. No secrets or restricted data were added. The existing smoke setup and application routes were untouched.
- scripts/check_phase11_fixture.py, tests/test_phase11.py, docs/data/M5_DATASET_GUIDE.md, docs/data/DATA_DICTIONARY.md, docs/reports/REAL_DATA_VALIDATION_REPORT.md and this report. Extra test cases were appended to the new test file.
- Architecture: private originals → chronological and integrity checks → deterministic panel → private catalog and split Parquet → pinned training config → direct feature generation, validation, selection and holdout report. The DVC evaluation stage combines the latter steps to preserve the existing selection boundary. No API contract changed.

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Availability | Authorized originals | Empty input folder | REAL_DATA_VALIDATION_REPORT.md | BLOCKED
Integrity | Validate original files | Negative fixture tests only | test_phase11.py | BLOCKED
Preprocessing | Materialize real panel | 30 synthetic series, 57,390 training and 840 locked observations | Smoke replay test | BLOCKED
Provenance | Original SHA-256 and acceptance | Hash and pinning code tested on fixture, no real version | validation.json contract | BLOCKED
Leakage tests | Future mutations leave origin unchanged | Sales and price invariance, locked dates and selection tests pass | Forecasting and holdout suites | PASS
DVC | Reproduce real training and evaluation | Two synthetic invocations only | check_phase11_fixture.py | BLOCKED
Separation | No silent fallback | Incomplete originals refused, explicit synthetic source prefix and separate root | Fixture and missing-file tests | PASS for implementation

## Execution evidence

Commands below assume the activated project environment, temporary coverage 7.10.7 and a disposable COVERAGE_FILE. Counts overlap. Do not sum them.

- `python -m ml.ingestion.phase11` exited 1 with BLOCKED and installation guidance. Example YYYY-MM-DD was refused by read_attestation_file.
- `dvc dag phase11/dvc.yaml` showed prepare_panel → evaluate_panel after local state access was available. `python scripts/check_phase11_fixture.py` ran DVC init --no-scm then repro phase11/dvc.yaml twice, all exit 0. Dataset versions matched and the final holdout contained 90 synthetic predictions. This tests replay, not two independent clean builds. No real performance benchmark was possible.
- `python -m coverage run --source=ml.ingestion.panel,ml.ingestion.phase11 -m pytest tests/test_phase11.py tests/test_forecasting.py tests/test_ingestion_holdout.py -q -ra --tb=short --disable-warnings` returned 40 passed, 0 failed, 0 skipped in 84.89 s before the last six test additions.
- Final focused run using the same command with tests/test_phase11.py alone returned 16 passed, 0 failed, 0 skipped in 8.27 s. `python -m coverage report -m` reported 95% panel, 86% phase11, 90% combined (156 statements, 15 missed). This is not total project coverage.
- Broader interim run below returned 181 passed, 1 failed, 3 skipped in 283.56 s. Sandbox denied junction creation. `python -m pytest tests/test_m5_sources.py::test_symlink_escape_rejected -q --disable-warnings` outside that restriction returned 1 passed in 0.30 s. The three real tests remain skipped. No fresh full-suite run after the additions.

```powershell
python -m coverage run --source=ml.ingestion.panel,ml.ingestion.phase11 -m pytest tests/test_phase11.py (Get-ChildItem tests/test_m5*.py,tests/test_ingestion*.py).FullName tests/test_forecasting.py tests/test_profiles.py tests/test_phase03_configs.py -q -ra --tb=short --disable-warnings
ruff check .
ruff format --check ml/ingestion/phase11.py ml/ingestion/panel.py scripts/check_phase11_fixture.py tests/test_phase11.py
mypy ml/ingestion/panel.py ml/ingestion/phase11.py scripts/check_phase11_fixture.py tests/test_phase11.py --follow-imports=silent
```

Ruff lint and four-file formatting passed. Targeted mypy passed after correcting the provenance type. The expanded test file was also checked separately. Historical vulnerability findings remain open.

## Limitations and next gate

Prior Phase 02 work was intentionally left unstaged. The new commit alone cannot reproduce this working tree. Integrate the reviewed hardening changes, including the private ignore rules, before using a clean checkout. Verify rights and private storage before handling originals. The source checks validate shape and consistency, not authenticity. Optional Kaggle validation history is an alternative, not a second combined panel. Full downstream expansion, model memory, unknown event publication times, forecast quality and real artifact recovery remain unverified. The next required evidence is authorized smoke preparation and controlled real DVC replay. No later phase or release is approved.
