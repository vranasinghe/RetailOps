# Phase 09 security audit

## Threats and current controls

| Threat | What exists | What this phase did not prove |
|---|---|---|
| Unauthorized deployment | Activation is administrator-only in the API tests. | The Compose API was not given an admin password, and no deployment was requested. |
| Dataset poisoning | Ingestion rejects negative sales, duplicate keys, and paths outside the data root. | No new poisoning drill beyond the existing tests and the CI fixture. |
| Artifact tampering | `require_checksum` raises `ArtifactChecksumError` on a mismatched hash. | The live MLflow artifact store was not re-hashed. |
| Credential exposure | Compose requires `RETAILOPS_POSTGRES_PASSWORD`. Grafana exits when its admin password is empty. Secret scan found no private keys, AWS access-key IDs, or GitHub tokens. | Test fixture passwords remain in the test and e2e files. They are local fixtures. |
| Unauthorized pipeline execution | Pipeline start requires an operator role in the API tests. | The training worker was not started. |
| Denial of service | Login is rate-limited in `test_login_rate_limit_and_csrf`. Compose sets `mem_limit` and `cpus`. | Those limits were not observed under memory pressure. |
| Business-data access | Readiness does not echo the database URL. The database-down drill asserted the password was absent from the check result. | PostgreSQL was reachable from the API container on the Compose network, which is required. |

## Scans

`uv run python scripts/scan_secrets.py` printed `secret scan: no high-confidence credential patterns`.

`uv run --with pip-audit pip-audit` against the project virtualenv exited 1:

| Name | Version | ID | Fix versions |
|---|---|---|---|
| diskcache | 5.6.3 | PYSEC-2026-2447 | none printed |
| diskcache | 5.6.3 | PYSEC-2026-2447 | none printed |

`uv.lock` attaches `diskcache` to `dvc-data`. DVC is a development dependency. The API image is built with `uv sync --no-dev`. An earlier `uv export` file could not be audited because pip-audit failed while building `cffi`. That attempt is not a clean bill of health.

`npm audit` in `apps/web` reported 3 vulnerabilities: 1 moderate and 2 critical.

| Package | Severity | Advisory |
|---|---|---|
| `@vitest/mocker` | moderate | GHSA-82fw-gwwq-j7x9 and GHSA-qxg6-89mg-rqv8 |
| `vitest` | critical, via the rows above and tinypool | GHSA-5xrq-8626-4rwp, GHSA-82fw-gwwq-j7x9 |
| `tinypool` | critical | GHSA-5gmw-xhrv-c9v3 and GHSA-85c8-ppgw-ccpr |

Accepted for this phase: these packages are test dependencies. The production web image is the Next.js standalone output, and Vitest is not the server command. They were not upgraded because Vitest 4 conflicts with the installed `@types/node` range used by the current test setup.

Docker Scout 1.25.0 scanned `retailops-web:local` and printed `Detected 13 vulnerable packages with a total of 37 vulnerabilities` at high or critical severity. The packages in that SARIF were Debian `util-linux`, `glibc`, `perl`, `pcre2`, `apt`, `pam`, and `zlib`, plus npm `undici`, `brace-expansion`, `sigstore`, `tar`, `ip-address`, and `pacote`. The API and MLflow images were not scanned. No container CVE was patched in this phase.

## Unresolved

Upload size limits and file-type checks for a user upload endpoint were not added. The ingestion path reads files already inside the data root. Backups of PostgreSQL and MinIO were not taken. Arbitrary Python model unpickling remains a standing risk if an untrusted artifact is loaded. The API image is about 4.6 GB because the runtime lock includes the training and monitoring libraries.
