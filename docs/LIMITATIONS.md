# Limitations

**Date:** 2026-11-30

Each item cites the report or the code that established it. None of these sentences is a production approval.

## Data

- The only validated dataset version used for published scores is synthetic smoke `b3e3c82959344c99`. M5 files were not downloaded. Phase 02 records M02-05 as blocked, so that milestone is CONDITIONAL PASS (`docs/milestones/PHASE_02_REPORT.md`).
- The CI fixture in `tests/fixtures/ci/` is a separate fifteen-item, three-day synthetic file. It is not the smoke catalog row and it is not M5.
- Serving reads target-date events and SNAP from the trainable frame. A target date after that frame ends has no calendar row, so `target_is_event` is 0 and `target_snap` is null for it. The raw calendar file is not read at serve time.
- Inventory multiplies the mean one-day prediction of the newest completed forecast job by the lead time. That is a flat rate. It does not follow the shape of demand across the lead time.
- Intermittent demand and cold-start items are not a separate model family. Zero sales stay zero. A series with no history is not given an imputed forecast in the Phase 03 trainer.

## Models

- Holdout metrics in `docs/milestones/PHASE_03_REPORT.md` are for 15 series and horizons 7, 14, and 28 (`n = 45`) on the synthetic smoke panel. They are not a claim about a retail chain.
- Optuna was not run. M03-07 remains open, so Phase 03 is CONDITIONAL PASS.
- Naive and seasonal naive were rejected. LightGBM version 3 is the champion. XGBoost version 4 was eligible and was not selected (`docs/milestones/PHASE_04_REPORT.md`).
- After approval, the `challenger` alias still points at version 3.

## Registry and release

- Artifact storage for MLflow is the local file tree, including the Compose volume `mlflow-artifacts`. MinIO is declared in Compose and is not wired as the artifact store.
- Prefect `p09-deployment` fails closed and does not move the champion alias (`pipelines/README.md`).
- The API does not list deployments. The console states that gap. Activation and rollback exist as administrator calls. The forced-failure restore was tested with `MemoryRegistry`, not by moving the file-backed alias (`docs/milestones/PHASE_06_REPORT.md`).
- A live rollback of file-backed version 3 was not performed.

## Operations

- GitHub Actions ran once on 2026-11-30 and failed. The causes were fixed locally on 2026-12-14 and have not been re-run on GitHub.
- The API image measured in Phase 09 is about 4.6 GB because the runtime lock includes the training libraries.
- Docker Scout reported vulnerable packages in `retailops-web:local`. The API and MLflow images were not scanned. `diskcache` 5.6.3 is a development-environment finding from `dvc-data`. Vitest and tinypool findings are test-only. Details are in `docs/audits/PHASE_09_SECURITY.md` and `docs/milestones/PHASE_09_REPORT.md`.
- Prometheus was not started as a server. Grafana 13.3.2 loaded `retailops-ops` once in Phase 07 and the container was removed.
- There is no backup job for PostgreSQL or for MLflow artifacts.
- Inference latency was not measured. The Locust run hit `/health/live` and `/health/ready` only.
- Node.js on this machine was 24.16.0. ADR-0009 names 24.22.3.

## Demonstration

- `RETAILOPS_DEMO_MODE` defaults to false. Turning it on does not by itself publish a host. A public visitor still needs a process that is reachable. This repository does not open that process on the internet.
- The visitor account can read whatever the API is configured to read, including registry metadata when a tracking URI is set. Do not point a demonstration process at a tracking store you do not want a viewer to read.

## Portfolio

- The text in `docs/PORTFOLIO.md` is prepared for venuja.online. It was not copied into that site, and no cloud project was created.
