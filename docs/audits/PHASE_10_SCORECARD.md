# Phase 10 scorecard

**Date:** 2026-11-30  
**Total:** 78 / 100

The target in the brief is 90. This score is not raised to meet that target. A missing capability scores zero inside its category. A capability that exists only as a Compose service that was not started does not receive the points of a running service.

| Category | Score | Maximum | Evidence |
|---|---:|---:|---|
| Software architecture | 8 | 10 | Packages `apps/api`, `apps/web`, `ml`, and `pipelines` are the running design. `docs/diagrams/IMPLEMENTED.md` names the same Compose services as `infrastructure/compose.yaml`. Two points are withheld because MinIO is not the artifact store and the tracking, orchestration, training, and monitoring profiles were not started. |
| Data engineering | 8 | 10 | Phase 02 ingestion, validation, and raw checksums passed on synthetic smoke `b3e3c82959344c99`. The CI fixture test passes. Two points are withheld because M02-05 is blocked: no M5 files and no M5 row counts. |
| ML methodology | 12 | 15 | Leakage tests, rolling-origin selection, and four families are in Phase 03. Holdout WAPE 0.13295485140703583 is from that report. Two points are withheld because Optuna was not run. One point is withheld because those metrics are not an M5 evaluation. |
| Experiment tracking and model registry | 8 | 10 | Phase 04 logged four runs and approved LightGBM version 3. Checksum mismatch aborts load. One point is withheld because `challenger` still points at version 3. One point is withheld because the live version list on 2026-11-30 showed empty alias arrays while `champion_version` was `3`. |
| Pipeline automation | 7 | 10 | Nine Prefect flows are implemented. Phase 05 executed them or recorded a real failure. P09 still fails closed. The training worker and Prefect server in Compose were not started. The screenshot of `data/pipelines/evidence.sqlite` shows historical rows, including a P06 failure text from before serving existed. |
| Monitoring and continuous training | 11 | 15 | Phase 07 stored drift, pending actuals, replay, and a retrain request that left the alias at version 3. Four points are withheld because this Phase 10 process had an empty monitoring database, so the console correctly showed no stored report, and because the Prometheus server was not started. |
| Backend engineering | 4 | 5 | Sessions, roles, forecast jobs, inventory, and the read-only demonstration gate are tested. One point is withheld because the API does not list deployments. |
| Frontend and UI/UX | 4 | 5 | Ten pages render API data. The Phase 10 screenshots show the visitor session, dataset `b3e3c82959344c99`, and champion version 3. One point is withheld because the experiment payload has no metrics and the forecast page had no job to chart. |
| DevOps and deployment | 3 | 5 | Phase 09 built the images and started the core profile. Phase 10 `docker compose -f infrastructure/compose.yaml --profile core config --quiet` exited 0. Two points are withheld because GitHub Actions has never run and the API image is about 4.6 GB with unscanned API and MLflow images. |
| Testing and reliability | 9 | 10 | Phase 10 `uv run pytest -q`: 86 passed, 0 failed, 0 skipped, 38 warnings, 125.52s. Vitest: 9 passed. Playwright, after the demo servers were stopped: 2 passed in 14.6s. One point is withheld because the load test does not cover inference and the workflows were not executed on GitHub. |
| Security and documentation | 4 | 5 | Argon2id, CSRF, the demonstration write ban, the Phase 09 scans, and the Phase 10 document set. One point is withheld because accepted vulnerabilities remain and there is no backup job. |
| Total | 78 | 100 | |

Unbuilt items that scored zero inside those deductions: M5 ingestion, Optuna, a live file-backed rollback, a public deployment, a started Prometheus server, a wired MinIO artifact store, and an executed GitHub Actions run.
