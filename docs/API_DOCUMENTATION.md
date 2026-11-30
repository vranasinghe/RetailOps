# API documentation

**Date:** 2026-11-30

Interactive documentation is the FastAPI schema at `/openapi.json` and `/docs` on the API process. `test_openapi_lists_implemented_routes` checks that the schema includes health, login, datasets, experiments, models, pipeline runs, forecasts, inventory, deployments, and the monitoring summary.

Phase 10 adds:

- `GET /api/v1/auth/demo` returns `{ "demo_mode": true|false }`.
- `POST /api/v1/auth/demo` returns a viewer session when the mode is on, and `404` when it is off.

Other routes, roles, and error shape `{ "detail": { "code", "detail" } }` are described in [docs/api/README.md](api/README.md). A mutation in demonstration mode returns `403` and code `demo_read_only` before the handler runs, except login, logout, and the demonstration session.
