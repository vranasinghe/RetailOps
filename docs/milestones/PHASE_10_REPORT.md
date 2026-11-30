# Phase 10 report

**Phase:** 10 — Release and portfolio preparation  
**Date:** 2026-11-30  
**Status:** PASS  
**Audit score:** 78 / 100  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The milestone criteria pass. The score is below the brief's target of 90 because unfinished work was not given points. This process is not a production deployment. Nothing was published to venuja.online, and no paid cloud resource was created. The portfolio repository was not modified.

## 1. Counts from this phase

`uv run pytest -q` reported `86 passed, 38 warnings in 125.52s`. Failed: 0. Skipped: 0. That run included the four new demonstration tests. A later type-check fix changed only how one test reaches the application state. `uv run pytest tests/test_phase10_demo.py -q` then reported `4 passed in 2.19s`. The full suite was not repeated after that edit.

`uv run mypy` on the five touched Python files reported `Success: no issues found in 5 source files`. `uv run ruff check` and `uv run ruff format --check` passed on those files. The full-repository ruff and mypy commands were not repeated.

Vitest 3.2.4 in `apps/web`: 2 files, `9 passed`. Failed: 0. Skipped: 0. `npx eslint src --max-warnings 0` passed before the screenshot script was added. That script is outside `src`.

Playwright, after the screenshot servers were stopped: `2 passed` in 14.6s. Failed: 0. Skipped: 0. An earlier attempt failed because Next.js refused a second dev server while port 3022 was already running. That failure is a lock conflict, not a product assertion failure. The successful run is the one counted.

`docker compose -f infrastructure/compose.yaml --profile core config --quiet` exited 0. The core profile was not started again.

## 2. Champion alias

Before the demonstration process, and again after it was stopped, `get_model_version_by_alias("retailops-demand", "champion")` on `data/mlflow/tracking.sqlite` printed `3`. The demonstration process rejected writes. It was not asked to activate or roll back.

## 3. What was added

- `RETAILOPS_DEMO_MODE`. Off by default. When on, the API seeds `visitor` as a viewer with a random password that is not logged or returned. `POST /api/v1/auth/demo` opens that session and is rate-limited. Every other change returns `403` `demo_read_only`, including an administrator write. Login and logout still work.
- The login page shows **Enter the read-only demonstration** only when the API reports the mode. The console shows a banner and hides queue, pipeline, inventory, deployment, and user-creation controls.
- The document set named in section 31 of the brief, the diagrams in `docs/diagrams/IMPLEMENTED.md`, the case study, the demo script, and `docs/PORTFOLIO.md`.
- `docs/portfolio/thumbnail.svg`, a graphic mark. It is not a screenshot.
- Screenshots in `docs/portfolio/screenshots/` from the running console.

## 4. Demonstration that actually ran

The API listened on `127.0.0.1:8022` with demo mode on, application database `sqlite:///data/phase10-demo.sqlite`, data root `data`, pipeline file `data/pipelines/evidence.sqlite`, and the file-backed tracking URI. `RETAILOPS_DATABASE_URL` and the administrator variables were empty. The Next.js dev server listened on `127.0.0.1:3022` with `RETAILOPS_API_ORIGIN=http://127.0.0.1:8022`.

`curl.exe` without a cookie received `401` from `GET /api/v1/auth/me`. `POST /api/v1/auth/demo` returned username `visitor` and role `viewer`. A following `GET /api/v1/auth/me` with that cookie returned the same role. `GET /api/v1/models` returned `champion_version` `3`.

Both processes were then stopped.

The screenshots show:

- Login, with the demonstration button.
- Overview: liveness `live`, readiness `ready`, database `not_configured`, champion version 3, one catalog report, 10 stored pipeline runs, and no monitoring report.
- Data: version `b3e3c82959344c99`, outcome `PASS`, source labeled synthetic and not M5.
- Experiments: experiment `retailops-demand` and four `FINISHED` run ids, including `e86204daf5254ae7ab330be1bd766009`. The page states that the metrics are not in that payload.
- Registry: champion version 3. Each version row showed an empty alias list.
- Forecasts: the queue form hidden. No job was stored in the disposable database, so no chart was drawn.
- Monitoring: no stored drift report. Forecast performance text: actual sales are not available.
- Pipelines: the visitor cannot record a request. The historical store shows `p01` through `p05` completed. The stored `p06-forecast` row still contains the older failure text that serving depended on Phase 06. That text is the row in `evidence.sqlite`. It is not a new execution from this phase.
- Deployments: no deployment list, and activation and rollback closed.

## 5. Lifecycle check

| Step | What was verified in this phase | What was not repeated |
|---|---|---|
| Installation | `uv run pytest` used the locked environment. Compose config exited 0. | A second clone directory was not created. |
| Ingestion | The running catalog returned `b3e3c82959344c99` with outcome `PASS`. | `stage-smoke` was not run again. |
| Training | The full suite includes the forecasting tests. | The training CLI was not run again. |
| Tracking | The console listed the four finished runs. Champion read printed `3`. | `publish` was not run. |
| Pipelines | Historical rows were readable. Phase 05 remains the execution record. | Prefect was not started. |
| Serving | Phase 06 tests passed inside the 86. The demo database had no forecast job. | A new forecast job was not created, because demo mode forbids it. |
| Monitoring | The empty monitoring database rendered an empty state. Phase 07 tests passed inside the 86. | No new drift report was computed. |
| Replay and retraining | Covered by the existing Phase 07 tests in the suite. | No new replay clock was started. |
| Deployment and rollback | The write ban returned `demo_read_only` for an administrator `POST /users` in `test_demo_mode_rejects_an_administrator_write`. Rollback of the file-backed alias was not performed. | |

## 6. Acceptance

| ID | Result | Evidence |
|---|---|---|
| M10-01 | Pass | Root `README.md` gives `uv sync`, the local API, the console, demo mode, and the core Compose command, including the required password variable and the localhost URLs. `docker compose ... config --quiet` exited 0. A second clone directory was not created. |
| M10-02 | Pass | `docs/diagrams/IMPLEMENTED.md` uses the Compose service names and marks profiles that were not started. |
| M10-03 | Pass | `docs/PORTFOLIO_CASE_STUDY.md` repeats figures that appear in the phase reports, including holdout WAPE 0.13295485140703583 and the Phase 09 Locust summary. |
| M10-04 | Pass | The PNG files in `docs/portfolio/screenshots/` are from the process in section 4. `thumbnail.svg` is marked as a graphic, not a screenshot. |
| M10-05 | Pass | `docs/LIMITATIONS.md` and `docs/audits/PHASE_10_SCORECARD.md` cite the reports. Unbuilt items are deducted. |

There is no "should" row for this milestone. Status is **PASS**.

## 7. Deployment blockers

These do not overturn the milestone score. They block a production or public claim.

- M5 was not ingested. Published scores are the synthetic smoke panel.
- Optuna was not run.
- The file-backed champion was not rolled back in a live drill.
- Prefect, Prometheus, Grafana, MinIO, and the training worker were not started in this phase. MinIO is not the MLflow artifact store.
- GitHub Actions has never run.
- The API image is about 4.6 GB. Docker Scout findings on the web image, and the `diskcache` and Vitest findings from Phase 09, are unpatched.
- There is no backup job.
- Inference latency was not measured. The Locust result is health routes only, and it was not repeated.
- The version list returned empty alias arrays while the champion field said version 3.
- The experiment run payload does not include MAE, RMSE, WAPE, RMSSE, or bias.
- No deployment was made to venuja.online.

## 8. Portfolio text

The description prepared for the site is in `docs/PORTFOLIO.md`. It was not copied there.
