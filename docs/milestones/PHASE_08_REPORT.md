# Phase 08 report

**Phase:** 08 — Enterprise frontend and UI/UX  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The console is a Next.js App Router application in `apps/web`. It shows the API response for each page, including empty lists, a missing forecast job, and forecast performance that is still pending. It does not fill those states with a model score. This process is not a production deployment. PostgreSQL was not started.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. Nothing was committed or pushed. |
| Node.js | 24.16.0. npm 11.13.0. ADR-0009 names Node.js 24.22.3 for the container image. This machine ran 24.16.0. |
| Next.js | 16.4.6, React 19.3.0, Tailwind CSS 4.3.3, Turbopack |
| UI libraries | TanStack Query 5, Recharts 3, Lucide, Zod 4, Radix dialog. Buttons and the confirm dialog follow the local shadcn-style primitives. React Hook Form is not installed. Forms use the browser constraint validation and typed submit handlers. |
| API identity | `GET /api/v1/auth/me` returns the signed-in username and role. The cookie remains the credential. |
| Champion | A read of `data/mlflow/tracking.sqlite` still shows alias `champion` on `retailops-demand` at version `3`. The browser tests set an empty tracking URI and do not call activate or rollback. |
| Screenshots | Taken from the running dev server during Playwright, at 1280×800 and 390×844. The Next.js dev badge is visible in those captures. |

## 2. What was implemented

- One shell: navy sidebar, white surfaces, slate canvas `#F8FAFC`, emerald actions. Below the `md` breakpoint the sidebar collapses behind a menu button.
- Ten routes: Overview, Demand Forecasts, Inventory Intelligence, Data Management, ML Pipelines, Experiments, Model Registry, Monitoring, Deployments, and Settings.
- Login stores the CSRF token from the login JSON in `sessionStorage` and sends it as `x-csrf-token` on mutations. The session cookie is HttpOnly and is not read by the page.
- Role checks hide export, pipeline and inventory writes, and user administration. The API still enforces those rules.
- Dataset, pipeline, user, and audit lists page through `limit` and `offset`. The dataset filter applies to the current page in the browser.
- The forecast chart uses a solid blue series for recorded history and a dashed emerald series for the prediction. The job payload has predictions only, so the history series stays empty and the caption says so.
- Inventory copy comes from the `source` field. `synthetic`, `recorded`, and `missing` each have their own sentence. A missing row is not shown as zero stock.
- Monitoring prints `concept_drift_claimed` from the payload and leaves forecast performance as the pending sentence returned by the API.
- Deployment history is an empty state because the API does not list deployments. The request action records a request and does not move the champion alias.

## 3. Evidence

`npm test` in `apps/web`: Vitest 3.2.4, 2 files, 8 tests passed.

`npx eslint src --max-warnings 0` passed.

`npx playwright test`: 2 passed in 14.2s. One project is Chromium at 1280×800. The other is Chromium at 390×844. The test types the username and password, presses Enter, opens all ten destinations, checks that the page text has no `99.9%` and no `accuracy score`, checks that the document does not scroll sideways, loads job id `missing-job` and sees `not_found: forecast job not found`, looks up a missing item and sees “No inventory row. The quantity is not filled in.”, sees dataset `b3e3c82959344c99` labeled “Synthetic dataset. This is not the M5 file.”, and sees “actual sales for this forecast are not available”.

`uv run pytest tests/test_phase06.py::test_auth_me_reads_the_session -q` passed in 5.09s. The full Python suite was not re-run. The route is additive.

`uv run ruff check tests/test_phase06.py apps/api/app/api/v1.py` passed.

Champion read after the UI work: version `3`.

Screenshots:

- `docs/milestones/phase08-overview-1280.png`
- `docs/milestones/phase08-overview-390.png`
- `docs/milestones/phase08-forecasts-1280.png`
- `docs/milestones/phase08-forecasts-390.png`
- `docs/milestones/phase08-data-1280.png`
- `docs/milestones/phase08-monitoring-390.png`

The overview in those shots says “No champion alias” because the Playwright API was started with an empty MLflow URI. That sentence is the registry response for that process. It is not a change to the file-backed alias. The same shots say liveness is live, readiness is ready, the database check is `not_configured`, one catalog report exists, and the pipeline store is empty. Forecast error and monitoring stay pending or absent.

## 4. Acceptance

| ID | Result | Evidence |
|---|---|---|
| M08-01 | Pass | Playwright opened all ten headings against the disposable API, including empty monitoring and the `not_found` forecast job. |
| M08-02 | Pass | Performance text is the API sentence “actual sales for this forecast are not available”. The test rejects `99.9%` and `accuracy score`. |
| M08-03 | Pass | `forecastSeries` leaves `history` null. The chart draws history in solid `#2563EB` and prediction in dashed `#059669`, and the caption says the job response has no history. |
| M08-04 | Pass | Missing inventory is labeled as not filled in. A `synthetic` source uses the sentence “Synthetic inventory. This is not a store count.” The catalog row for `b3e3c82959344c99` is labeled synthetic and not M5. |
| M08-05 | Pass | The Playwright test waits for hydration, types both fields, and presses Enter before it reaches Demand Forecasts. |
| M08-06 | Pass | Both viewports completed the journey, and each page stayed within the viewport width. |

## 5. Limits

The browser tests do not render a forecast chart from a completed job, because the loaded id is a missing job. The chart distinction is covered by the series helper and the component. Activation and rollback stay off the deployments page so a click cannot move the champion when the API has no deployment list to choose from. An administrator can still call those routes directly. The Next.js dev indicator overlaps the lower edge of the 390px captures. That badge is the dev server, not a console control.
