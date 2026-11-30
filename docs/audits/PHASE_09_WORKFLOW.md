# Phase 09 workflow verification

A single live pass from ingestion through rollback was not run, because that pass would train and could move alias `champion`. The final pytest run of 82 passed tests is the evidence for the pieces below. Alias `champion` on `retailops-demand` was read after the Compose check and was version 3.

| Step | Evidence in the passing suite |
|---|---|
| Dataset ingestion | `test_smoke_ingest_is_idempotent_and_keeps_raw_bytes` and the CI fixture transform. |
| Validation failure stops training | `test_invalid_dataset_does_not_train`. |
| Training and evaluation | `test_successful_ingestion_features_training_and_evaluation`. `champion_moved` is false in that evaluation. |
| Registry and approval gate | `test_logged_run_has_metrics_and_aliases_follow_approval`, `test_rejection_keeps_the_existing_champion`. |
| Deployment failure keeps the previous champion | `test_failed_activation_restores_the_previous_champion`. |
| Forecast generation | `test_forecast_job_records_champion_version_and_origin` and `test_real_champion_scores_one_origin_without_moving_the_alias`. |
| Monitoring and retraining request | `test_forecast_without_actuals_is_pending_in_the_api` and `test_sustained_drift_requests_retraining_without_moving_the_champion`. |
| Rollback | Covered for the in-memory registry by the activation and rollback tests. Not executed against the file-backed alias. |
| Console journey | Playwright: login, ten pages, missing forecast, missing inventory, synthetic dataset label, pending performance text. |

The Compose core profile proved a separate path: empty PostgreSQL, Alembic upgrade, API liveness, and API readiness with `database: ok`. It did not ingest data or register a model.
