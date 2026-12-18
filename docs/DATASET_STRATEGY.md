# Dataset strategy

**Status:** Phase 02 pipeline is implemented for local files. `ingest-m5` checks the M5 files against the chronology below before ingesting them. No M5 file has been supplied in this workspace, so that chronology is still unverified against a real `calendar.csv`.  
**Date:** 2026-11-30  
**Decision:** ADR-0006, ADR-0007

## 1. Primary source

| Item | Value |
|---|---|
| Name | M5 Forecasting Accuracy |
| Publisher | Kaggle competition, University of Nicosia / Makridakis team |
| Page | https://www.kaggle.com/competitions/m5-forecasting-accuracy/data |
| Paper | Makridakis, Spiliotis, Assimakopoulos, International Journal of Forecasting, 2022. https://doi.org/10.1016/j.ijforecast.2021.11.013 |
| Organizer methods repo | https://github.com/Mcompetitions/M5-methods |

Expected files, to be verified by checksum after an authorized download:

| File | Role |
|---|---|
| `sales_train_evaluation.csv` | Preferred sales file. Wide daily unit sales through `d_1941`. |
| `sales_train_validation.csv` | Sales through `d_1913`. Accepted only if the evaluation file is absent, with the shorter holdout rule in ADR-0006. |
| `calendar.csv` | Date, weekday, week, events, SNAP flags for CA, TX, and WI. |
| `sell_prices.csv` | Weekly price by store and item. |
| `sample_submission.csv` | Not a training source. Ignored by ingestion. |

Published chronology, **unverified against a local `calendar.csv`**:

| Day id | Expected date | Role |
|---|---|---|
| `d_1` | 2011-01-29 | First labeled day |
| `d_1913` | 2016-04-24 | End of the validation file and end of the selection window |
| `d_1914`–`d_1941` | 2016-04-25 to 2016-05-22 | Locked report window when the evaluation file is used |
| `d_1942`–`d_1969` | 2016-05-23 to 2016-06-19 | Competition private horizon. Labels are not in the sales training files and will not be synthesized. |

Milestone 02 fails its manual check if the downloaded calendar disagrees with this table, until the table is corrected from the file. The correction is a documentation change, not a silent override in code.

Hierarchy expected from the M5 documentation: item, department, category, store, state. About 3,049 items, 10 stores, 3 states (CA, TX, WI), and 30,490 item-store series. These counts are literature figures. The ingestion report prints the counts of the file that was actually read.

## 2. License and handling

Historical competition rules restricted competition data to non-commercial use and required acceptance of the rules. This project does not provide legal advice. The operator reads the current rules on Kaggle before downloading.

Handling rules:

- Do not commit raw, interim, or processed M5 data.
- Do not add a Kaggle API token to the repository or to CI secrets for an automatic full download.
- Do not fetch unofficial re-uploads inside the pipeline.
- Write a `LICENSE_NOTE` on each dataset version that names the source URL and the date the operator attested they accepted the rules.
- Synthetic rows carry `source=synthetic` and are never described as Walmart observations.

## 3. Profiles

Selection keeps every date for the chosen series. It never samples scattered days.

Sort key for items: `item_id` ascending, bytewise, as it appears in the header row of the sales file.

| Profile | Series rule | Use | Training budget |
|---|---|---|---|
| A Smoke | Store `CA_1` and the first 15 distinct `item_id` values that have at least one sales row in `CA_1`. | Unit tests and CI. | Minutes, one thread family. |
| B MVP | Stores `CA_1` and `TX_2`. The first 200 distinct `item_id` values that appear in both stores. Two states so SNAP flags differ. | Local demo and dashboard. | One CPU training job at a time. Optuna off unless requested. |
| C Extended | Stores `CA_1`, `TX_2`, and `WI_1` (one store in each state) and every item present in all three. | Scalability and a broader backtest. Not on every pull request. | Manual. |
| D Full | Every series in the chosen sales file. | Optional, only when the operator has the RAM and time. | Manual. |

If a profile's intersection has fewer series than requested, ingestion fails with a clear count. It does not pad with random items.

The synthetic CI fixture is Profile A shaped: 15 items, store `CA_1`, 120 daily rows, with one holiday, one missing price week, one duplicate key, and one negative sales row used only by the negative-path test. The generator is the specification. The numbers are invented and labeled.

## 4. Ingestion contract

1. Resolve paths inside the configured data root. Reject `..` segments.
2. Compute SHA-256 per file before parsing.
3. If a dataset version with the same multiset of checksums exists, return it.
4. Parse wide sales to columns `item_id`, `dept_id`, `cat_id`, `store_id`, `state_id`, `d`, `unit_sales`.
5. Map `d` through `calendar.csv` to a date. Unmapped day ids fail the run.
6. Join prices on `store_id`, `item_id`, `wm_yr_wk`. A missing price stays null.
7. Check that the sales grain is unique on (`item_id`, `store_id`, `date`).
8. Write parquet under `data/processed/<dataset_version>/`. Do not modify `data/raw`.
9. Commit metadata in one database transaction after the parquet write succeeds. If the transaction fails, delete the new parquet directory. If the process dies between the write and the commit, a startup sweep removes processed directories with no dataset version row.
10. Emit a JSON ingestion report: counts, null counts, duplicate counts, time span, file checksums, duration, outcome.

Partial failure must leave the previous dataset version queryable.

## 5. Validation outcomes

| Outcome | Meaning | Training |
|---|---|---|
| `PASS` | Schema, keys, ranges, and continuity checks passed. | Allowed |
| `PASS_WITH_WARNINGS` | Passed, with non-blocking findings such as a high share of zero-demand series. | Allowed, warning stored |
| `FAIL` | Schema, negative sales, duplicate keys, or broken calendar join. | Blocked |
| `QUARANTINED` | File parsed but a configured share of series failed continuity or identity checks. | Blocked |

Negative prices and negative sales fail. Zero sales do not. Extreme high sales warn. They are not deleted, because promotions exist in this domain.

Pandera 0.36.0 (PyPI, requires Python `>=3.10`) is the schema library. A custom check is used where Pandera has no built-in for a rule. The outcome enum is ours either way.

## 6. Feature leakage rules

Restated from ADR-0006 so the data module and the model module share one statement:

- At origin `T`, sales features use dates `<= T`.
- Targets are dates `> T`.
- Future calendar fields are allowed.
- Future prices are allowed only from an explicit price plan.
- The locked window's actuals are not readable by the splitter used for Optuna.

## 7. Lineage

Each derived table records `parent_dataset_version_id`, `code_version`, `feature_version`, and `transformation_name`. The data management page shows that chain. Lineage is not inferred from file timestamps.

## 8. What Milestone 02 must verify on the real file

- Column names match this document or the document is amended from the file.
- Day `d_1` maps to the calendar date in the file.
- Series counts are printed from the file.
- A repeated ingestion returns one version.
- The synthetic negative tests still fail closed.

Until that verification, every count in section 1 is an expectation from published descriptions, not a measurement of a local file.
