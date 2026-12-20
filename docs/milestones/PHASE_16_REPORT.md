# Phase 16 · Cloud infrastructure and deployment

2026-12-18 · codex/phase-16-cloud · implementation c4cd989d38910c104561632e67cc3531fc12bf49

**PARTIAL · cloud UNVERIFIED · release blocked.** Six fully demonstrated local checks of eight, 75/100 equally weighted. No paid resource created. Phase 15 blockers remain in force. No real M5 data, production secrets or external service deployment.

## Objective and changes

Prepare a low-cost single-host staging stack and measure its recoverability. Modified API and MLflow Dockerfiles for isolated dependency packaging and S3 access. Added infrastructure/compose.vm.yaml, Caddyfile, environment.py, recovery.py, nightly.sh, size.py, drill.py, tests/test_phase16.py, four [deployment guides](../deployment/LOCAL_DEPLOYMENT.md) and two [operational guides](../operations/BACKUP_AND_RESTORE.md). Retained numerical and training dependencies for compatibility. Training runs separately in the exercise using the same image.

## Measurements

Docker Desktop Linux containers on Windows. Compare with python infrastructure/size.py retailops-api:phase15 retailops-api:p16 using cumulative gzip layer bytes from Docker save and their inflated lengths. Docker Desktop's total footprint is a distinct measure.

Measure | Phase 15 | Phase 16 | Reduction
---|---:|---:|---:
Docker reported | 4.59 GB | 2.13 GB | 53.6%
Compressed bytes | 1231061910 | 588598451 | 52.2%
Uncompressed bytes | 3067072512 | 1427822592 | 53.4%

Local staging-023e8aa3 and restore-023e8aa3 used independent volumes and random credentials. A scikit-learn linear regression trained on three synthetic points produced 9.0 for input 4. MLflow registered JSON coefficients and a separate API-container process checked the digest and prediction. One object was archived. The original volumes were removed before restoring all three databases and the current object into an empty project. The Alembic query succeeded and the prediction remained 9.0. Source snapshot age at simulated incident was 4.344 seconds. Recovery through verified inference took 58.844 seconds with cached images and an existing host. The 24-hour RPO and four-hour RTO require further drills under load, off-host recovery and monitoring.

Earlier attempts exposed co-located training exit 137 and MLflow logged-model lookup failure. Moved training to a separate process container and registered the artifact URI directly. Initial lifecycle lookup on an empty bucket reported no policy, then initialization installed a 90-day noncurrent version rule.

Ruff passed. Mypy passed on 155 files. Nine targeted Phase 15 and 16 tests passed, zero failures or skips, one warning. Coverage and full regression suite were not measured for this phase. Nightly Bash syntax passed. Scheduling and remote CI remain unverified.

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Docker startup | Core and storage healthy | API, web, PostgreSQL, MLflow and MinIO started, migration succeeded | drill.py startup | PASS
Durable artifacts | Retrieve after replacement | Recovered version 1 with matching digest and inference | Drill above | PASS
Database backup | Authenticated snapshot | Three pg_dump archives and one object verified | recovery.py | PASS
Restore | Fresh target works | 58.844 seconds to inference | restore-023e8aa3 | PASS
Credentials | Isolate services | Separate projects and scoped storage key, shared project DB superuser remains | compose.vm.yaml | PARTIAL
Reproduction | Document deployment and recovery | Six guides and runnable exercise | deployment and operations guides | PASS
Staging smoke | Local app and model usable | Web login HTTP check, API health and inference succeeded | staging-023e8aa3 | PASS
Cloud | Reachable secured host | No paid approval or provisioned target | [Cloud plan](../deployment/CLOUD_DEPLOYMENT.md) | UNVERIFIED

## Release dependencies

The upstream MinIO pulls failed. A digest-pinned legacy image was used only for local validation. Replace it with maintained storage, resolve security findings, rescan all images and separate database privileges. Validate off-site backup, TLS and firewall rules, optional Prefect and monitoring profiles, full RetailOps model families and a larger restore before public deployment. [Cost estimates](../deployment/COST_ESTIMATION.md) are planning assumptions.
