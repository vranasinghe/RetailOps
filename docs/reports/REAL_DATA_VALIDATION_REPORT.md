# Phase 11 real-data validation • 2026-12-18

**BLOCKED. No real-data metrics.**

The local path data/raw/m5 exists but contains no CSV files. No RETAILOPS_M5_DIR override was set. configs/m5.local.yaml exists, unlike the prior Phase 02 report. No acceptance was performed. No download was attempted. The public Kaggle data and rules pages returned no readable text in this audit. See the [installation and rights guide](../data/M5_DATASET_GUIDE.md).

Running `.venv\Scripts\python -m ml.ingestion.phase11` returned:

```json
{"status": "BLOCKED", "error": "missing M5 files: sales_train_evaluation.csv or sales_train_validation.csv, calendar.csv, sell_prices.csv. Put authorized CSVs in data/raw/m5. See docs/data/M5_DATASET_GUIDE.md"}
```

Real original checksums, dates observed, validation status, series and row counts, training version, artifact sizes, time, memory and errors are unmeasured for all four profiles. An empty directory does not satisfy the availability gate. The local Phase 03 score belongs to synthetic data.

When inputs are authorized, record the private validation.json path and a reviewed digest, actual counts and holdout boundaries, profile, warnings, code revision, model metadata and two DVC runs. Match the dataset version across ingestion and evaluation. Do not publish data or private metadata. A passing fixture run cannot close this report.
