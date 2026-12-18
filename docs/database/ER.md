# Application database

Alembic revisions live in `apps/api/alembic`. `0001` creates the initial tables. `0002` adds `ix_forecast_rows_job` on `forecast_rows.job_id`.

The application database does not copy MLflow or Prefect tables. `model_version`, `dataset_version`, and `prefect_flow_run_id` are external identifiers. Dataset reports stay in the Phase 02 catalog SQLite file. Pipeline execution rows stay in the Phase 05 run SQLite file.

Tests upgrade SQLite. Phase 09 started PostgreSQL 18.7 inside the core Compose profile, observed a ready database check, and stopped the containers. Alembic in that run used `RETAILOPS_APP_DATABASE_URL`. A later clone still has to run the Compose command itself. The diagram below is the application schema. MLflow and Prefect use separate databases created by `infrastructure/postgres/init-databases.sql`.

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o{ audit_events : acts
    forecast_jobs ||--o{ forecast_rows : contains
    forecast_jobs ||--o| forecast_tasks : schedules
    forecast_tasks {
        string job_id PK,FK
        string fingerprint UK
        string owner
        string filters
        int attempts
        float ready
        int done
        int total
        string failure
    }
    inventory_recommendations {
        string id PK
        int revision
        string state
        string snapshot
        string decision
        string changes
        string created_at
        string expires_at
    }

    users {
        string id PK
        string username UK
        string password_hash
        string role
        string created_at
    }
    sessions {
        string id PK
        string user_id FK
        string csrf_token
        string expires_at
        string created_at
    }
    login_attempts {
        string id PK
        string client_key
        int success
        string attempted_at
    }
    audit_events {
        string id PK
        string actor
        string action
        string target
        string request_id
        string outcome
        string created_at
    }
    forecast_jobs {
        string id PK
        string status
        string dataset_version
        string origin
        string horizons
        string model_name
        string model_version
        string feature_pipeline_version
        string error
        string created_at
        string finished_at
    }
    forecast_rows {
        string id PK
        string job_id FK
        string item_id
        string store_id
        string origin_date
        string target_date
        int horizon
        float prediction
        string model_version
        string dataset_version
        string feature_pipeline_version
    }
    inventory_positions {
        string id PK
        string item_id
        string store_id
        float on_hand
        int lead_time_days
        float safety_stock
        string source
        string as_of
    }
    deployments {
        string id PK
        string model_name
        string version
        string previous_champion
        string rollback_of
        string status
        string health_detail
        string requested_by
        string decided_by
        string note
        string created_at
    }
    pipeline_requests {
        string id PK
        string flow_name
        string idempotency_key
        string status
        string prefect_flow_run_id
        string requested_by
        string created_at
    }
```

`audit_events.actor` stores the username string. It is not a foreign key, so a deleted or unknown actor can still be recorded. `login_attempts` is keyed by client host and is not tied to a user row.
