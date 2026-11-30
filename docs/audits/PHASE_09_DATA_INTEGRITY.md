# Phase 09 data-integrity audit

The CI fixture is `tests/fixtures/ci/`. It has fifteen synthetic items, store `CA_1`, and three days. It is not the M5 file. `tests/test_ci_fixture.py` transformed it with profile `smoke` into 45 rows and one zero sale. Dropping the day columns produced `missing_column` and an empty frame.

Existing ingestion tests still cover duplicate series, duplicate prices, unmapped days, temporal order, negative sales, negative prices, gaps, and path traversal. They passed in the final suite of 82 tests.

The core Compose migration applied Alembic to a new PostgreSQL 18.7 volume and exited 0. This phase did not inspect the resulting tables with `psql`. Readiness after that migration reported `database: ok`.

No object-storage backup was executed. MinIO was not started.
