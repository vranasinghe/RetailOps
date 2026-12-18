# Phase 14 · Scalability and performance engineering · 2026-12-18

**PASS for offline engineering evidence · 100/100** for eight equally weighted Phase 14 acceptance checks. This evaluates the measurement and implementation work. The service missed provisional targets above ten clients. No production approval or real-data capacity certification is implied.

Branch `codex/phase-14-scalability` from b83a9222e4f509585d4af32937998cc8b7248d57. Implementation 5aa02f59014b7a817a71c26d16e762e47da0ddea. Existing unrelated ingestion and documentation edits were present during testing and excluded from the commits.

## Objective and implementation

Measure ingestion, training, batch prediction, HTTP and inventory costs. Bound work and expose durable, reviewable forecast execution. Start with a synthetic profile and SQLite query probe. Compare the same panel before and after changes. Keep original objectives and record overload.

- Added apps/api/alembic/versions/0005_forecast_tasks.py, apps/api/app/forecast_worker.py and infrastructure/compose.forecast.yaml for durable claims, retries, attempt deadlines, cancellation, recovery and deployment configuration. A database queue makes the task, job and audit atomic. The standalone consumer uses the same logic as the local drainer.
- Modified apps/api/app/api/{deps,router,schemas,v1}.py, core/config.py, db/tables.py, main.py and services/{forecast_jobs,registry}.py under the same application root. Added product paging, job summaries, single-series inference, version-aware caching, scoped batches, progress, streaming exports and checksum-verified version loading. Shortened authentication transactions and serialized local SQLite submissions.
- Modified ml/forecasting/features.py, ml/forecasting/phase12/fixture.py and ml/serving/forecast.py for grouped operations, scalable synthetic panels and consistent category maps across chunks.
- Modified apps/web/src/app/(console)/forecasts/page.tsx, apps/web/src/components/forecast-chart.tsx and apps/web/src/lib/types.ts. Added apps/web/src/components/forecast-page.test.tsx. Forecast results page in groups of 48. The chart loads on demand and separates series. Active jobs poll, show progress and allow authorized cancellation.
- Added tests/test_phase14.py and scripts/{profile_phase14,load_phase14,check_phase14}.py. Updated [API docs](../api/README.md). Added [worker operations](../operations/FORECAST_WORKER.md), [benchmark](../reports/PERFORMANCE_BENCHMARK.md), eight PHASE_14_*.json measurements linked there and this report.

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Genuine load | Seven routes over five concurrency levels | TCP sweep, 2,604 requests, plus 1,400 confirmation requests | [Sweep](../reports/PHASE_14_VALIDATION.json) | PASS
Reproducibility | Repeatable command, environment and inputs | Seed 42, versions, body sizes, duration, pooled connection peaks, cache states and checker | [Method](../reports/PERFORMANCE_BENCHMARK.md) | PASS
Tested limits | Distinguish tested load from supported load | Tested through 100, ten met objectives, 25 missed three latency objectives | [Confirmation](../reports/PHASE_14_CONFIRMATION.json) | PASS
Multi-series | Multiple selectors and full panel | 30 synthetic stores, 240 series, 720 predictions in 0.510 s for full batch | Sweep batch records | PASS
Regressions | Locate and remeasure bottlenecks | Pool exhaustion, SQLite tail latency, grouped feature time and memory tradeoff recorded | Benchmark change history | PASS
Memory | Record actual RSS | Final sweep peak training RSS 495,579,136 bytes, peak HTTP 463,450,112 | Sweep stage samples | PASS
Errors | Include failures | 67 of 2,604 stress attempts failed, 0 of 1,400 at ten clients | Sweep and confirmation status counts | PASS
Capacity claims | Explicit boundaries | Synthetic, single-host, short, route-isolated tests only | Operator guide and benchmark | PASS

## Checks and security

Final distinct targeted checks across runs total **133 passed, 0 unresolved failures, 0 skipped**. The initial expanded Python run of tests/test_phase14.py, test_phase06.py, test_phase10_demo.py, test_phase13.py, test_phase12.py, test_forecasting.py and test_backend_deployments.py produced 118 passes and one failure. Prefect could not open its SQLite database during test_a_launched_validation_flow_completes. With a disposable writable PREFECT_HOME and database, the isolated rerun passed in 25.68 s. Phase 14 and Phase 06 also passed 25 checks together after the SQLite admission change. Vitest passed 14, including paging, chart selection, progress and cancellation. Earlier fixture and text encoding failures were corrected. No full repository or browser suite was run for this phase.

Coverage.py sampled the expanded run before the last admission and liveness refinements. Statement coverage was 89% over forecast_jobs, forecasting.features and serving.forecast combined (353 statements, 39 missed). No whole-project coverage claim. Ruff, targeted mypy (18 files), TypeScript, Next type generation, ESLint, Compose configuration and all eight evidence integrity checks passed. The secret scanner reported no high-confidence patterns.

Role and CSRF denials, concurrent duplicate submission, single claim, partial failure replay, in-flight cancellation, stale attempts, alias changes, migration downgrade and re-upgrade, and exact grouped feature parity were exercised. Remote registry and artifact security were outside the HTTP fixture. No external security assessment was performed.

## Remaining limitations and next steps

Do not advertise 25–100 client support. The final sweep recorded 24/100 and 43/200 uncached 503 responses at 50 and 100 clients respectively. The confirmation covered only 24.18 seconds of measured traffic. A local database, shared process resources, one session and fixture registry limit generalization. Test PostgreSQL, separate hosts, real registry access, worker process failure and mixed-load endurance before deployment. The Compose overlay was validated as configuration only. Existing databases, registry aliases and deployments were not migrated or changed.

Apply migration 0005 in a backed-up environment before use. Drain old jobs, supervise the worker and define retention. The admission threshold is soft under concurrency. The trainable panel must fit memory. Full M5 may exceed the row and file guards. Profile authorized real data before changing those limits or designing partitioned reads. Real M5 validation remains pending.
