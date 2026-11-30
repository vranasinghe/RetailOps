# Testing strategy

**Date:** 2026-11-30

## Layers

| Layer | Command | What it covers |
|---|---|---|
| Python unit and API | `uv run pytest` | Ingestion, leakage, registry, flows, permissions, monitoring, drills, demonstration mode |
| Types and lint | `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` | The locked 3.12 environment |
| Console unit | `npm test` in `apps/web` | Role gates and forecast series labels |
| Console browser | `npm run test:e2e` | Keyboard login and ten pages against a disposable API |
| Load | `tests/perf/locustfile.py` | Health routes only |
| Secret scan | `uv run python scripts/scan_secrets.py` | High-confidence token patterns |
| Containers | `docker compose config` and the image builds | Phase 09. Not re-proven by GitHub |

## What is intentionally out of band

The disposable Playwright API sets an empty MLflow URI so a browser test cannot move the file-backed champion. Forecast chart rendering with a completed job is covered by the series helper. A full-browser chart from the file-backed model is a manual capture, not that automated test.

GitHub Actions in `.github/workflows/` repeats the local checks when a repository exists. Those workflows have not run.

Counts from each phase stay in that phase's report. Phase 10 records the counts it actually produced.
