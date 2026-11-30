# Software requirements

**Date:** 2026-11-30  
**Status:** Satisfied only where a milestone report or a test names the behavior.

| Requirement | Evidence |
|---|---|
| Health without leaking the database URL | Phase 01 and the readiness drill in Phase 09 |
| Versioned dataset ingestion with a refuse path | Phase 02, status CONDITIONAL PASS because M5 is absent |
| Chronological forecast selection | Phase 03, status CONDITIONAL PASS because Optuna was not run |
| Registry aliases and human approval | Phase 04. Champion version 3 |
| Nine orchestrated flows | Phase 05. P09 fails closed |
| Authenticated serving, inventory, rollback in the gateway | Phase 06. Live file-backed rollback was not run |
| Drift, pending actuals, replay, retrain request | Phase 07 |
| Ten-page console bound to the API | Phase 08 |
| Compose core, CI files, scans, Locust health profile | Phase 09. GitHub Actions was not executed |
| Read-only public demonstration | Phase 10. `RETAILOPS_DEMO_MODE` |

Requirements that remain unmet: an M5 ingest with published row counts, Optuna trials, a deployment list in the API, a live rollback of the file-backed champion, a started Prometheus server, backups, and a public deployment.
