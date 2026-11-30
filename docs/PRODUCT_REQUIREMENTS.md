# Product requirements

**Status:** Approved as the Milestone 00 baseline. Requirements are specified, not implemented.  
**Date:** 2026-11-30

Priority uses MoSCoW. "Must" items are required for the program definition of done. Milestone IDs show the first milestone that is expected to deliver the behavior.

## 1. Functional requirements

### Identity and access

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-AUTH-01 | Must | A user can log in and log out with a username and password. | 06 |
| FR-AUTH-02 | Must | The server stores passwords with a memory-hard hash (Argon2id). Plaintext passwords are never stored or logged. | 06 |
| FR-AUTH-03 | Must | Sessions expire. Cookies used for auth are HttpOnly. CSRF protection applies to cookie-authenticated mutations. | 06 |
| FR-AUTH-04 | Must | Roles are Administrator, ML Engineer, Business Analyst, and Viewer. Every mutating API checks the role on the server. | 06 |
| FR-AUTH-05 | Must | Demo users are created only by a seed script fed from the environment. Default passwords are not hardcoded for a public deploy. | 06 |
| FR-AUTH-06 | Must | Security-relevant actions append an audit record: actor, action, target, timestamp, request id, outcome. | 06 |

### Data

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-DATA-01 | Must | An authorized user can import the supported M5 files from a local path. | 02 |
| FR-DATA-02 | Must | Import records checksum, source note, license note, and row counts. | 02 |
| FR-DATA-03 | Must | A second import of the same bytes does not duplicate rows. | 02 |
| FR-DATA-04 | Must | Wide sales become a daily series joined to calendar, product, store, and weekly price. | 02 |
| FR-DATA-05 | Must | Join failures and schema violations produce `FAIL` or `QUARANTINED` and cannot be trained. | 02 |
| FR-DATA-06 | Must | Zero unit sales remain zero. They are not imputed to missing. | 02 |
| FR-DATA-07 | Must | Missing weekly price means "not offered," not a price of zero. | 02 |
| FR-DATA-08 | Must | Profiles A–D select whole series by a documented sort, never by dropping random days. | 02 |
| FR-DATA-09 | Must | Raw files are not overwritten by derived output. | 02 |
| FR-DATA-10 | Should | DVC can track processed artifacts without committing them. | 02 |

### Features and models

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-ML-01 | Must | Feature code builds lags 1, 7, 14, 28, rolling mean 7/14/28, rolling standard deviation, calendar fields, category, department, store, state, and price-at-origin. | 03 |
| FR-ML-02 | Must | Training and serving call the same feature function. | 03 |
| FR-ML-03 | Must | A test fails if a feature uses sales after the forecast origin. | 03 |
| FR-ML-04 | Must | Naive and seasonal-naive baselines are scored on the same folds as the boosters. | 03 |
| FR-ML-05 | Must | LightGBM and XGBoost train on Profile A in CI and on Profile B for the demo. | 03 |
| FR-ML-06 | Must | Selection uses rolling-origin splits ending at or before `d_1913`. The locked window is not a tuning set. | 03 |
| FR-ML-07 | Must | Reports include MAE, RMSE, WAPE, RMSSE, and bias, including zero-denominator cases. | 03 |
| FR-ML-08 | Should | Optuna can run a configured trial budget on backtest folds only. | 03 |
| FR-ML-09 | Could | WRMSSE is reported when, and only when, the hierarchy weights are implemented and tested. | 09 |

### Registry, pipelines, and serving

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-OPS-01 | Must | Every training run logs dataset version, checksum, git SHA, feature version, parameters, seed, windows, metrics, duration, and the model artifact. | 04 |
| FR-OPS-02 | Must | Champion and challenger are MLflow aliases. Stage APIs are unused. | 04 |
| FR-OPS-03 | Must | The nine Prefect workflows in the brief exist, with retries, timeouts, and idempotency keys. | 05 |
| FR-OPS-04 | Must | Overlapping retraining runs are rejected. | 05 |
| FR-OPS-05 | Must | The API exposes the resource families in the brief under `/api/v1`, with pagination, validation, and error schemas. | 06 |
| FR-OPS-06 | Must | Training and full-catalog forecast generation return a job id. They do not hold the HTTP request until training finishes. | 06 |
| FR-OPS-07 | Must | The inference process loads the champion once, validates the feature schema, and stamps each prediction with model version and origin date. | 06 |
| FR-OPS-08 | Must | A failed activation does not unload the previous champion. | 06 |
| FR-OPS-09 | Must | An administrator can roll back to a prior champion version. | 06 |
| FR-OPS-10 | Must | Quality gates can reject a candidate. Rejection keeps the incumbent. | 04 |

### Monitoring, replay, and inventory

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-MON-01 | Must | Data-quality checks cover nulls, schema, freshness, duplicates, and unexpected categories. | 07 |
| FR-MON-02 | Must | Drift reports name the reference window, current window, sample size, test, and threshold. | 07 |
| FR-MON-03 | Must | Accuracy stays "pending" until actuals for that origin and horizon exist. | 07 |
| FR-MON-04 | Must | Prometheus scrapes API latency, error rate, and pipeline failure counters without product-id labels. | 07 |
| FR-MON-05 | Must | Replay advances a clock and withholds later actuals from features and training. | 07 |
| FR-MON-06 | Must | Replay can demonstrate the nine scenarios in the brief. Injected shocks are labeled synthetic. | 07 |
| FR-INV-01 | Must | Reorder suggestions use on-hand, lead time, and safety stock when those inputs exist. | 06 |
| FR-INV-02 | Must | Missing inventory inputs return an insufficient-data result. | 06 |
| FR-INV-03 | Must | Synthetic inventory is labeled synthetic in the API and the UI. | 06 |

### Dashboard

| ID | Priority | Requirement | Milestone |
|---|---|---|---|
| FR-UI-01 | Must | One shell covers Overview, Forecasts, Inventory, Data, Pipelines, Experiments, Registry, Monitoring, Deployments, and Settings. | 08 |
| FR-UI-02 | Must | Pages render loading, empty, and error states from live API responses. | 08 |
| FR-UI-03 | Must | Forecast charts distinguish actual history from future predictions. | 08 |
| FR-UI-04 | Must | The light theme uses the specified palette and meets contrast for text on those surfaces. | 08 |
| FR-UI-05 | Should | Keyboard access works for navigation, forms, and confirmation dialogs. | 08 |

## 2. Non-functional requirements

| ID | Requirement | Verification |
|---|---|---|
| NFR-01 | Lightweight metadata endpoints: report p95. The design target is under 300 ms on the documented laptop for Profile A metadata. A miss is reported. It is not hidden. | Locust in Milestone 09. |
| NFR-02 | Single-request inference: report p95. The design target is under 500 ms where the hardware allows. | Locust in Milestone 09. |
| NFR-03 | No HTTP worker blocks on a training loop. | API test that the POST returns a job before training completes. |
| NFR-04 | Seeds are fixed for training and synthetic data. | Re-run test compares metrics within a documented tolerance. |
| NFR-05 | Dependencies are pinned with a lockfile. | `uv.lock` and the frontend lockfile exist from Milestone 01. |
| NFR-06 | Secrets are environment variables or a local untracked env file. `.env.example` contains names only. | Secret scan in CI from Milestone 01. |
| NFR-07 | Uploads are size-limited, type-checked, and resolved inside the data directory. | Security tests in Milestone 09. |
| NFR-08 | Structured logs include a correlation id and do not include passwords, tokens, or raw request bodies. | Log review in Milestone 06 and 09. |
| NFR-09 | Migrations apply on an empty database and on a database already at the previous revision. | Alembic test from Milestone 01, expanded as tables appear. |
| NFR-10 | Containers for first-party apps run as non-root. | Image check in Milestone 09. |

## 3. API shape (baseline)

Routes are versioned under `/api/v1`. The brief's list is the baseline. Milestone 06 may split collection routes where REST requires it, and must record the change in the API document. Operational routes `/health/live`, `/health/ready`, and `/metrics` stay unversioned.

Authorization matrix (server-enforced):

| Action | Administrator | ML Engineer | Business Analyst | Viewer |
|---|---|---|---|---|
| Read forecasts, inventory, monitoring summaries | Yes | Yes | Yes | Yes |
| Export forecasts | Yes | Yes | Yes | No |
| Trigger pipelines, request deployment | Yes | Yes | No | No |
| Approve or reject a model, deploy, roll back | Yes | No | No | No |
| Manage users, roles, settings | Yes | No | No | No |
| Read the audit log | Yes | No | No | No |

## 4. Requirement traceability

Each later milestone report maps completed requirement IDs to tests. A requirement without a test or a documented manual check stays open. This file does not mark any FR as done.
