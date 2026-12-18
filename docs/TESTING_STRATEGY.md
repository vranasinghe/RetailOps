# Verification matrix

Use a disposable workspace with no restricted inputs. Run uv sync --frozen --all-groups, then uv run --frozen pytest -m "not real_m5". The Phase 19 report gives local evidence. Run npm ci inside apps/web before the console checks.

Layer | Entry point | Failure protected against
---|---|---
Contract | tests/test_phase19.py | Schema drift, credentials echoed in validation, mismatched fixture
Data and leakage | tests/test_phase12.py and tests/test_phase19.py | Future targets influencing earlier forecasts
Inventory | tests/test_phase13.py and tests/test_phase18.py | Constraint violation, spoilage, stockout accounting, unpaired paths
Security | tests/test_phase15.py | Unauthorized operation, CSRF, unbounded input and log disclosure
Integration | tests/test_pipelines.py and tests/test_rollback_drill.py | Interrupted workflows and incorrect champion recovery
Web | npm test and npm run test:e2e | Component states, authenticated keyboard navigation, mobile overflow and inventory review
Performance | scripts/profile_phase14.py and scripts/load_phase14.py | Batch latency and overload. Use only isolated approved targets.
Deployment and backup | infrastructure/drill.py and tests/test_phase16.py | Disposable migration, integrity checks and fresh restore
Monitoring | tests/test_phase17.py and infrastructure/prometheus/test.yml | Delayed labels, missing reports and alert timing

For statement coverage run `uv run --frozen --with coverage coverage run --source=apps/api/app,ml,pipelines -m pytest -m "not real_m5"` and `uv run --frozen --with coverage coverage report -m`. Review API service coverage against 80% and critical decision paths against 90%. Do not count skips. Coverage does not establish safe release. Separate authorized private evaluation from routine CI. The browser harness uses an empty registry. Browser rendering of a real approved model, multi-host promotion failure, external notification delivery and real supplier outcomes remain unverified.