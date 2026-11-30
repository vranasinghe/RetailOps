# ADR-0007: Do not vendor the M5 dataset

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Proposed. No data files have been downloaded.

## Context

The primary dataset is the M5 Forecasting Accuracy competition data: `sales_train_validation.csv`, `sales_train_evaluation.csv`, `calendar.csv`, and `sell_prices.csv`. Kaggle's historical competition rules limited competition data to non-commercial use and required participants to accept the rules. Those rules are not an open-source license. Redistributing the raw files in Git would ignore that constraint and would also store a large binary in history.

The competition paper is Makridakis, Spiliotis, and Assimakopoulos, *M5 accuracy competition: Results, findings, and conclusions*, International Journal of Forecasting 38(4), 2022, https://doi.org/10.1016/j.ijforecast.2021.11.013.

Automated tests need a deterministic fixture that does not require Kaggle credentials.

## Decision

- Raw M5 files are supplied by the operator after they accept the current Kaggle rules. They live under `data/raw/` and are gitignored.
- The project does not bypass Kaggle authentication, does not commit raw or processed M5 extracts, and does not download the full dataset in CI.
- CI and unit tests use a small synthetic generator that matches the documented column names and is labeled `synthetic` in its dataset version.
- Profile subsets are deterministic selections of whole series (see the dataset strategy). They are derived locally and are not committed.
- Every imported dataset version stores source URI, license note, file checksums, row counts, and a validation outcome. The same checksum is a no-op replay, not a second copy.
- DVC tracks processed artifacts when an operator opts in. DVC remote credentials stay in the local DVC config, not in Git.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Commit a sample of real M5 rows | Still redistribution of competition data. |
| Download from an unofficial mirror in CI | Bypasses the license path the brief forbids. |
| Generate only synthetic data and call it M5 | Would misstate the data source. Synthetic data is allowed and must be labeled. |

## Consequences

- A clean clone runs tests without Kaggle.
- Dashboard copies that depend on M5 say which dataset version and license note apply.
- Milestone 02 cannot be completed until an authorized local copy is present for the manual ingestion check. Automated tests still pass on the synthetic fixture.
