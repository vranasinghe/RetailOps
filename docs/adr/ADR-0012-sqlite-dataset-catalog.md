# ADR-0012: SQLite dataset catalog until PostgreSQL is provisioned

- **Status:** Accepted for Phase 02
- **Date:** 2026-11-30
- **Implementation status:** Active

## Context

The ingestion contract calls for a transactional dataset-version record and a sweep of processed directories that have no catalog row. Phase 01 did not start PostgreSQL. Inventing a connection to a database that is not running would make the pipeline unusable.

## Decision

Store dataset versions in `data/catalog/datasets.sqlite`, which is gitignored with the parquet outputs.

- Inserts run inside a SQLite transaction.
- The idempotency key is unique. A second ingest of the same bytes, profile, code version, and thresholds returns the stored version.
- Parquet is written only for `PASS` and `PASS_WITH_WARNINGS`. A failure while recording the version deletes the new parquet directory.
- Startup removes processed directories whose version id is absent from the catalog.
- The PostgreSQL `dataset_versions` table remains the target once that service exists. This SQLite file is not described as that database.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Require PostgreSQL 18 in this phase | The operator deferred infrastructure. The data tests must run without it. |
| A JSON file rewritten in place | A crash during the rewrite can leave a truncated catalog. SQLite transactions avoid that. |
| No catalog | Idempotency and the training gate would have nothing durable to read. |

## Consequences

- Tests create the catalog under `tmp_path`.
- Moving to PostgreSQL is a later migration, not a silent change of primary key.
