# Technical case study

**Date:** 2026-11-30  
**Project:** RetailOps AI  
**Status of the system:** Local and reproducible. Not a production deployment.

## Question

Can one workstation show the machine-learning lifecycle for daily retail demand, with the evidence kept in the repository, without pretending the synthetic panel is the M5 competition?

## What was built

A FastAPI service, a Next.js console, an ingestion pipeline, four forecast families, an MLflow registry, nine Prefect flows, drift and replay checks, and Compose profiles. The console reads the API. It does not ship a hardcoded accuracy.

## Evidence

Only figures that appear in the milestone reports are repeated here.

- Ingestion of the synthetic profile is idempotent and keeps the raw checksum. Phase 02 status is CONDITIONAL PASS because M5 was not supplied. Pytest at the end of that phase: 27 passed.
- Phase 03 selected LightGBM. Holdout on 15 series and three horizons (`n = 45`): MAE 0.5081829876002258, WAPE 0.13295485140703583. Validation WAPE for LightGBM was 0.22279742025442464. Optuna was not run, so Phase 03 is CONDITIONAL PASS. Pytest: 40 passed.
- Phase 04 logged the runs. Champion version 3, run `e86204daf5254ae7ab330be1bd766009`, approver `phase04-local`. Versions 1 and 2 were rejected. Version 4 was eligible and not selected. Pytest: 50 passed.
- Phase 05 completed the nine flows or recorded a real failure. P06 and P09 failed closed and left champion version 3 loadable. Pytest: 57 passed.
- Phase 06 served a forecast job whose in-memory registry row carried version 3 and origin `2011-04-23`. A separate test loaded the file-backed champion, scored that origin at horizon 7, and read version 3 before and after. Pytest: 66 passed.
- Phase 07 stored drift reports and a retraining request that did not move the alias. Replay cannot read a sale after the simulated clock. Pytest: 76 passed. Grafana 13.3.2 loaded the dashboard and was removed.
- Phase 08 rendered ten pages against the API. Vitest: 8 passed. Playwright: 2 passed. Node.js on the machine was 24.16.0.
- Phase 09 measured Locust against health routes for 30 seconds on a LENOVO 82WK, 13th Gen Intel Core i9-13900HX, 31.75 GB RAM, 5 users, spawn rate 2. The printed summary was 1060 requests, 0 failures, p50 3 ms, p95 5 ms, p99 8 ms. The CSV for the same run records 1057 aggregated requests. Pytest: 82 passed. Vitest: 8 passed. Playwright: 2 passed.

## What went wrong on purpose

P09 refuses to move the champion even when the approval row says approved. That is a closed failure, not a successful deployment. The live file-backed alias was never rolled back. GitHub Actions never ran. The API image is about 4.6 GB.

## Conclusion

The lifecycle is executable on the synthetic smoke dataset, and the champion alias can be read as version 3. The project does not show a production retail deployment or a business saving.
