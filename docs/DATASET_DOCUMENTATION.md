# Dataset documentation

**Date:** 2026-11-30

The operating dataset is documented in [docs/DATASET_STRATEGY.md](DATASET_STRATEGY.md), [docs/DATA_DICTIONARY.md](DATA_DICTIONARY.md), and [docs/DATA_CARD.md](DATA_CARD.md).

Profiles in code are `smoke`, `mvp`, `extended`, and `full`. Smoke is the only profile with a validated catalog version in this workspace: `b3e3c82959344c99`. The generator is `ml.ingestion.synthetic`. The command is `uv run python -m ml.ingestion.cli stage-smoke`.

M5 is the dataset named in the brief. It is not present in this workspace. Calling the synthetic files M5 would be false.

## Ingesting the M5 files

The code path for M5 exists. No M5 file has been ingested here, so no M5 count is published yet.

1. Read and accept the competition rules at https://www.kaggle.com/competitions/m5-forecasting-accuracy/data, then download the files yourself. The pipeline never downloads, and no Kaggle token belongs in the repository or CI.
2. Put `sales_train_evaluation.csv` (or `sales_train_validation.csv`), `calendar.csv`, and `sell_prices.csv` in a folder inside the data root, for example `data/raw/m5/`. `data/` is gitignored. `sample_submission.csv` is ignored.
3. Run:

```powershell
uv run python -m ml.ingestion.cli ingest-m5 --data-root data --m5-dir data/raw/m5 --profile smoke --accepted-rules-on <YYYY-MM-DD>
```

Use the date you accepted the rules. It is stored in the license note of the dataset version, with the source URL.

What the command checks before anything is written:

| Check | Refusal |
|---|---|
| The three files are present. The evaluation sales file is used when both sales files exist. | `missing M5 files: ...` |
| The sales file holds exactly `d_1` to `d_1941` (evaluation) or `d_1913` (validation). | `M5ChronologyError` naming the day range found |
| `calendar.csv` maps `d_1` to 2011-01-29 and the last labeled day to 2016-05-22 (evaluation) or 2016-04-24 (validation). | `M5ChronologyError` naming the date found |
| The folder is inside the data root. | `path is outside the data root` |

If a published date in [DATASET_STRATEGY.md](DATASET_STRATEGY.md) turns out wrong against the real calendar, correct the table and the constants in `ml/ingestion/m5.py` together. Do not skip the check.

After the checks the files go through the same pipeline as the synthetic fixture: checksums, profile selection, calendar and price joins, quality outcome, and the locked 28-day holdout. With the evaluation file the holdout is `d_1914`–`d_1941` (from 2016-04-25). With the validation file it is the last 28 days of that file, and the dataset version's `source` is `m5:sales_train_validation`, which records the shorter history.

The `smoke`, `mvp`, and `extended` profiles read only their stores' rows from the sales file and only the selected series' rows from `sell_prices.csv`, in chunks. The `full` profile reads every series, and melting 30,490 series by 1,941 days needs several GB of RAM.

`tests/test_m5_ingestion.py` runs this path on a small synthetic fixture that has the M5 file names, columns, and day range. It is not M5 data.

The committed CI fixture is `tests/fixtures/ci/` with a README in that directory. `tests/test_ci_fixture.py` expects 45 transformed rows and one zero sale.
