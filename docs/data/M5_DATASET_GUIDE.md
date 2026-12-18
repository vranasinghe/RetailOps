# M5 historical evaluation

## Authorization and installation

Review the [official rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules) and [data page](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data) while signed in. ADR-0007 records historical non-commercial and redistribution restrictions. The current page text could not be independently retrieved in this audit. Confirm eligibility, terms and intended use yourself. Do not assume commercial rights. This project cannot accept rules or verify ownership. No API token is needed by the pipeline.

Keep the files on private storage. The current workspace is under OneDrive. Confirm cloud sync is disabled or permitted for restricted content before placing files here. Use an unsynced private checkout otherwise. Never publish raw extracts, predictions or figures.

1. Download and extract the authorized originals directly into data/raw/m5. Supply calendar.csv, sell_prices.csv and sales_train_evaluation.csv (preferred, 1,941 days) or sales_train_validation.csv (1,913 days). If both exist only evaluation is read. sample_submission.csv is ignored.
2. Use the existing configs/m5.local.yaml or copy configs/phase11.example.yaml if absent. Set m5.profile to smoke and replace the date placeholder with the actual personal acceptance date. Keep this file private. Do not reuse a test date.
3. Run from the project root in PowerShell with Python 3.12 and the locked environment. Ensure this checkout includes the Phase 02 hardening changes, including ml/ingestion/access.py, locks.py, read_attestation_file and the source-pinning forecast CLI.

```powershell
uv sync --locked --all-groups
. .\.venv\Scripts\Activate.ps1
python -m ml.ingestion.phase11
dvc repro phase11/dvc.yaml:prepare_panel
```

Inspect data/m5/phase11/validation.json before training. Verify original hashes against the authorized download, source series (30,490 expected for original M5), panel_profile, counts, dates, quarantine status and provenance. A matching shape cannot establish authenticity. Stop on any discrepancy. Reserve the locked targets until the evaluation protocol is fixed. Then run:

```powershell
dvc repro phase11/dvc.yaml
dvc repro phase11/dvc.yaml
```

Check model/metrics.json and holdout_predictions.parquet against training.json and validation.json under the same private root. Compare hashes, selected version, counts and metrics between runs. Record whether stages reran or were skipped. Use a separate private working copy for a clean rebuild or a different experiment because the current report and model filenames are reused. Do not reuse old outputs after a failed run. No alias changes or uploads are required.

## Profiles and costs

Profile | Series | Selection
---|---:|---
smoke | 30 | Historical strata
small | 300 | Historical strata
medium | 3,000 | Historical strata
full | 30,490 | Exact count required, no sampling

The Phase 11 wrapper checks the original sales and price files in chunks, ranks series by SHA-256 of ID within store, category, department and demand frequency, then alternates stores. Frequency bands count days with sales in the first 56 days (0, 1–13, 14–41, 42–56). This can overrepresent early inactive items. The selection is deterministic, not a population weighting scheme. The underlying catalog uses full to mean every row of the selected extract. Read panel_profile and provenance for the original scope. The legacy root smoke pipeline and real_m5 pipeline keep their original profile semantics.

Even smoke scans all original files. The existing downstream transform materializes selected long rows. Full evaluation expands to 59,181,090 observations before feature replication. Measure peak memory and free space before scaling. No full-scale feasibility claim.

For a disposable, synthetic integration test only run `uv run --group data-tools python scripts/check_phase11_fixture.py`. It creates an isolated temporary DVC project and discards outputs. It provides no proof of rights, real accuracy or real-data availability.
