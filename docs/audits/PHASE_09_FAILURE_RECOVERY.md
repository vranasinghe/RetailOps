# Phase 09 failure-recovery audit

`tests/test_phase09_drills.py` was executed in the final suite. Observed behavior:

| Drill | Observation |
|---|---|
| Database down | `readiness` against `127.0.0.1:1` returned `ready=False` and `checks={'database': 'unreachable'}`. The password string was not in the check result. |
| Artifact mismatch | `require_checksum` raised `ArtifactChecksumError` whose message contains `expected`. |
| Invalid dataset | The CI fixture without day columns returned `missing_column` and an empty frame. The older pipeline test `test_invalid_dataset_does_not_train` also passed and left the output directory absent. |
| Duplicate pipeline | `PipelineStore.begin` with the same flow and key returned `created=False` and the original row id. |

Also observed outside that file: the first Compose migration failed because `app` was not on the import path. After `PYTHONPATH` included `/opt/retailops/apps/api` and `/opt/retailops`, migrate exited 0.

Not executed against a live dependency:

| Case | Status |
|---|---|
| Object storage failure | MinIO was not started. |
| MLflow failure | The tracking profile was not started. |
| Prefect worker failure | The worker was not started. `test_killed_worker_is_reconciled_and_champion_still_loads` passed in pytest. |
| Rollback failure | Not re-run as a live alias change. `test_failed_activation_restores_the_previous_champion` passed against the in-memory registry. |

The file-backed champion stayed at version 3.
