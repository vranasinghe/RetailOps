# Post-audit remediation

**Local engineering verification only. Production release remains blocked.** Work started at 3b0a72c on codex/release-remediation. Earlier workspace edits, including Python source and pytest marker settings, were present during local testing. This report supplements the historical [Phase 20 audit](../audits/FINAL_PROJECT_AUDIT.md). No new production score is assigned.

## Security and CI

The API rejects conflicting length and transfer headers, duplicate origin, content type and CSRF headers, and unapproved empty origins in secure mode. CI retains dependency and container findings on failure. Python and npm audits, HIGH/CRITICAL image gates, commit-matched main checks and manual staging approval remain required. No vulnerability exceptions were added.

Local pip-audit 2.10.1 returned four advisories for orjson 3.13.0 (PYSEC-2026-4403 through 4406). No fixed version was listed. A targeted uv lock upgrade dry run produced no changes. npm audit returned zero vulnerabilities. The local secret pattern check, medium/high Bandit scan and uv lock and package consistency checks passed. These results do not establish an absence of vulnerabilities. Keep the dependency gate closed until patched and reverified.

### Container evidence

Trivy 0.77.0 local vulnerability scans used the Docker source and HIGH,CRITICAL filter. The [finding ledger](REMEDIATION_IMAGE_FINDINGS.csv) contains package occurrences, including repeated advisories across packages and images. Each scan metadata ID matched the locally inspected image. Zero means no reported matches within this scan scope.

| Image | Local SHA-256 | Critical | High |
|---|---|---:|---:|
| API | 7f904bc45eac697ebca4dd5b374dc831d45af27d15fd510e0e622e5a7c44939b | 0 | 49 |
| Web | e64fec79f769228a4b445bb7443f2a9359576fbcea12840ca0a5f4ccbb37dc81 | 0 | 0 |
| MLflow | ec612f535ee0964be3c5d48e5bbef7cb6217829c226c53f7173f3d285155ea37 | 0 | 49 |
| Smoke PostgreSQL | 424a781295bb953bc7d43c1fb45886c352c4d1ebf7641c60502f994422eb2c07 | 0 | 0 |

Before changing bases the application images had five critical and 159 high occurrences in total. API and MLflow now use digest-pinned Debian 13 Python images. The web build uses Alpine throughout. The original smoke database image separately had two critical matches. The replacement starts directly as uid 70 on a correctly owned tmpfs, removes the unused gosu executable and upgrades Alpine packages. Trivy warned that Alpine 3.25 was absent from its end-of-life list. Confirm support status and rescan before any deployment. No fixed version was reported for the remaining 98 HIGH occurrences. They still fail release policy. The MLflow executable reported version 3.18.0 offline.

## Deployment exercise

Build the four images from the repository root. The API, PostgreSQL and web images are sufficient for the disposable PostgreSQL exercise. Use trusted local Docker and a current Compose v2 installation. The API and web tags must refer to the intended builds. The profile refuses to fetch application tags.

```powershell
docker build -f infrastructure/docker/api.Dockerfile -t retailops-api:remediation .
docker build -f infrastructure/docker/web.Dockerfile -t retailops-web:remediation apps/web
docker build -f infrastructure/docker/postgres.Dockerfile -t retailops-postgres:remediation .
docker build -f infrastructure/mlflow/Dockerfile -t retailops-mlflow:remediation .
python scripts/smoke_staging.py
```

The [isolated profile](../../infrastructure/compose.smoke.yaml) has no published ports, external data mounts or persistent database. A random project uses temporary credentials, pinned PostgreSQL, a separate migration identity and an API role denied schema creation, migration table changes and audit updates/deletes. Application containers drop capabilities and use read-only roots. The [probe](../../scripts/smoke_staging.py) passed twice on the new API and web builds, before and after forced API replacement. It checked actual database privileges, database readiness, HTTP 401 for anonymous access, origin rejection, protected login cookies, CSRF issuance and web availability. The prior session row survived API replacement. Cleanup completed.

This tests a fresh core stack only. It does not migrate existing workstation or VM roles, exercise the registry or validate TLS, off-site data recovery, cross-host failover or cloud costs. The database is temporary by design. Keep the older legacy object-store profile isolated.

## Performance

The single-series endpoint keeps up to 128 prepared inputs in a process-local LRU. The fingerprint includes model and dataset versions, feature pipeline, filters, origin and horizons. Refresh always invokes the model with a defensive copy. Batch scoring still builds inputs for each chunk. The change targets repeated warm inputs and cannot establish cold or high-cardinality throughput. Historical Phase 14 refresh measurements included rebuilding features, so they are unsuitable for a direct speedup claim.

The first replay exposed interference from one shared account exhausting its 600 writes/minute quota. The application limit stayed unchanged. The CI gate requires the final ten-account protocol and rejects the diagnostic raised-limit file.

| Protocol | Sweep, 2,604 attempts | Ten clients, 1,400 attempts | Interpretation |
|---|---|---|---|
| One account at configured limit | [894 errors](REMEDIATION_MATRIX.json) | [206 errors](REMEDIATION_CONFIRMATION.json) | HTTP 429 responses remain visible |
| One account, lab limit 2,000 | [Zero errors](CAPACITY_MATRIX.json) | [Zero errors](CAPACITY_CONFIRMATION.json) | Diagnostic only |
| Ten accounts, limit 600 each | [Zero errors](MULTI_ACCOUNT_MATRIX.json) | [Zero errors](MULTI_ACCOUNT_CONFIRMATION.json) | Ten-client gate passed |

Ten-account confirmation p95 in ms was 40.25 health, 94.49 products, 91.02 cached, 196.27 refreshed, 174.37 submission, 121.39 inventory and 89.99 dashboard. Peak HTTP RSS was 344,129,536 bytes. At 25 clients health reached 102.91 ms against a strict 100 ms target. At 50 clients health, cached, submission and inventory missed. At 100 refreshed inference also missed. Retain the ten-client demonstration ceiling. These are short loopback SQLite tests with separate routes, a 240-series synthetic panel and a fixture registry. Measure mixed traffic on independent PostgreSQL and load hosts before changing operational limits.

```powershell
$env:PYTHONPATH = "apps/api"
$env:OMP_NUM_THREADS = "1"
python -m scripts.load_phase14 sweep.json --groups 10 --accounts 10
python -m scripts.load_phase14 confirmation.json --groups 10 --accounts 10 --rounds 20
python scripts/check_phase14.py sweep.json
python scripts/check_phase14.py --require-ten confirmation.json
```

Use fresh output paths. Omit --accounts 10 for the original single account or replace it with --capacity for the diagnostic run. The CI capacity job checks cardinality, rounds, account count, write limit, response consistency, latency and error thresholds. Remote execution awaits an authorized push and CI run.

## Regression evidence

The following targeted run produced 61 passes, zero skips, zero failures and four warnings in 55.57 seconds. The overlapping Phase 14 and 15 retest after updating the staging image list passed 22 tests. Ruff lint, formatting (333 files) and mypy (162 configured sources) passed. Full suite, new coverage, remote workflows, public ingress and real M5 evaluation were outside this verification.

```powershell
python -m pytest -q tests/test_phase06.py tests/test_phase14.py tests/test_phase15.py tests/test_phase16.py tests/test_phase17.py tests/test_phase19.py tests/test_phase20.py tests/test_health.py --disable-warnings --tb=short
uvx pip-audit==2.10.1 --path .venv/Lib/site-packages --progress-spinner off
npm --prefix apps/web audit --audit-level=high
uvx bandit==1.9.4 -r apps/api/app ml pipelines scripts -ll -q
python scripts/scan_secrets.py
trivy image --image-src docker --scanners vuln --severity CRITICAL,HIGH --exit-code 1 retailops-api:remediation
```

Repeat the image command for web, mlflow and postgres. The local collection used JSON output and counted findings. The example uses the blocking exit code used by CI. Do not promote until the dependency and image gates pass on a clean candidate with matching remote checks.

## FastAPI, Prefect and Ubuntu follow-up

FastAPI 0.165.2 and Prefect 3.9.8 remove orjson from the default application environment. The DVC dependency group remains opt-in and has a separate blocking audit. For synthetic DVC replay use `uv run --frozen --group data-tools python scripts/check_phase11_fixture.py`. The local application audit reported zero findings. The DVC audit reported four orjson 3.13.0 advisories with no available fix.

The API and MLflow candidates use digest-pinned Ubuntu 24.04 with Python 3.12. Local Trivy scans found zero HIGH or CRITICAL matches in both built images. In isolated containers the API loaded its numerical libraries and exposed 41 OpenAPI paths. MLflow returned HTTP 200 on its health endpoint with temporary SQLite storage. Targeted application tests passed 39/39. Synthetic DVC replay matched all 90 holdout predictions. No real M5 files were used.

The subsequent DVC upgrade probe found no compatible lockfile changes. The project now uses the existing preparation and evaluation modules directly, with no DVC or orjson dependency in the lockfile. The synthetic verification built two independent panels, matched source hashes and dataset version 934991d2b9ef6318, and compared all 90 holdout prediction rows. The local blocking dependency audit found no known vulnerabilities. The private runner uses the same entry point and was exercised only with synthetic inputs.
