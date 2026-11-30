# Database design

**Date:** 2026-11-30

The application schema, the Alembic revisions, and the ER diagram are in [docs/database/ER.md](database/ER.md).

PostgreSQL 18.7 is the server in the core Compose profile. Phase 09 started it, migrated the application database, observed `database: ok`, and stopped the containers. Tests still use SQLite. A passing SQLite suite does not replace a PostgreSQL test run of the whole suite.

MLflow and Prefect databases are created by `infrastructure/postgres/init-databases.sql` when the Postgres volume is first initialized. They are not tables in the application ER diagram.

There is no row-level security policy and no separate schema per tenant. One operator database is the design.
