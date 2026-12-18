# Phase 15 security assessment · 2026-12-18

**Release blocked.** This is a defensive review of RetailOps in the shared Windows workspace and a synthetic-only GitHub draft PR. No production environment, private customer data or live M5 observations were used. See the [permission matrix](PERMISSIONS.md) for defaults, deployment requirements and residual risks.

## What changed

- Added request size enforcement, JSON-only mutation bodies, secure-environment origin checks, response headers, bounded correlation IDs, sanitized validation errors and per-user mutation throttling. Kept Argon2id, server-side session expiry, CSRF, login throttling, audit events and role dependencies. Session cookies use Secure outside local development. The proxy must enforce TLS and restrict metrics and docs.
- Forecast cancellation is owner/admin-only. Original job reads remain shared under the single-organization policy. Pipeline summaries hide raw exceptions. Viewers and analysts see per-line flow metadata. Operator messages matching common credential indicators are withheld. This heuristic cannot identify every sensitive value.
- Model requests must match the configured registry name. Activation requires a pending record and the failure simulation header is local-only. Smoke tests and serving validate the established model source, run binding and SHA-256 before deserialization. No client-provided filesystem path is accepted by these routes. Registry writers are still trusted and promotion is manual.
- Bound ORM queries and fixed launcher arguments remain in use. There is no user file-upload handler. Application auth tests cover invalid requests, expiry, denied roles, CSRF and resource ownership. The tests are targeted checks, not proof that all paths are safe.
- Restricted Docker contexts and Git ignores. Actions use immutable references, read-only default permissions, synthetic-only CI, checksum-verified scanner binaries, hard audit failures, SBOM uploads and a separate main-only manual staging workflow. Private training requires explicit enablement on an isolated private runner. Environment protection settings were not changed.

## Execution evidence

Windows 11, Python 3.12.13, uv 0.10.8, Node 24.16.0, npm 11.13.0 and Docker Engine 29.8.2. Scanner packages ran in isolated environments. Review results at this date only. Advisory databases and OS package repositories change.

Tool | Observed result
---|---
npm audit | Four initial findings. Non-forced patch resolution removed the minimatch issue. The remaining test dependencies required a tested major upgrade to Vitest 4.1.12. Final audit zero, TypeScript and 14 unit tests passed.
pip-audit 2.10.1 | Six initial records including duplicate DiskCache advisory. Locked and installed DiskCache 5.6.4. Final scan returned four unresolved advisories on orjson 3.13.0. CI independently reproduced them.
uv | 273 installed packages compatible, lock check resolved 278. Reviewed npm outdated output. No blanket major-version upgrade. Deptry flagged local imports, transitive imports and possible unused dependencies. Alembic is used in migrations, argon2 and yaml have different import names. Scikit-learn remains part of model environment tracking. Review explicit Starlette and HTTPX dependency ownership in a separate lock change.
Bandit 1.9.4 | Initial local scan found 23 low findings and no medium or high issues. B101 assertions, B105 constant labels, B404/B603 subprocess wrappers and B607 executable resolution warrant review. Use trusted PATH and restrict pipeline launch privileges. CI medium/high gate passed.
Semgrep 1.190.0 | Initial local run used Python and OWASP top-ten rules. 228 rules, 163 targets, zero findings, one ignored file. CI reran the scan on the committed implementation.
Gitleaks 8.30.1 | One generic-key alert on a synthetic provenance SHA-256. Excluded only the reviewed historical commit/path/rule/line fingerprint in .gitleaksignore. Rerun over 24 commits found zero leaks. Repository secret pattern check passed.
Trivy 0.77.0 | Filesystem lock scan reported no vulnerabilities at scan time. This did not override pip-audit. Runtime image scans remain blocking. See full ledger below.
ZAP 2.17.1 | Passive proxy only on isolated loopback with no external network. Final disposable schema returned 200 for liveness and 401 for anonymous identity and users. Zero queued records and zero alerts. The first run without a DB returned two 503 responses and was superseded. No active crawl, authenticated DAST or external host testing.

## Unresolved Python advisories

The package index offered no newer orjson release during verification. The advisory source reported unknown severity. Treat all four as release blockers until patched or reviewed individually. Prefect depends on orjson in the application environment. DVC and sqltrie use it in development. Package presence is confirmed. Triggering conditions in RetailOps are unverified.

Identifier | Component and severity | Potential exposure | Mitigation, blocker and next action
---|---|---|---
PYSEC-2026-4404 / CVE-2026-111186 | orjson 3.13.0, unknown | Compact list or tuple serialization | Restrict pipeline inputs. No listed fix. Upgrade and retest serialization.
PYSEC-2026-4405 / CVE-2026-111189 | orjson 3.13.0, unknown | Decoding released memory views | Avoid passing released buffers. No listed fix. Review consumer paths and upgrade.
PYSEC-2026-4403 / CVE-2026-111182 | orjson 3.13.0, unknown | Decoder key reuse | Keep authorization decisions outside untrusted pipeline JSON. No listed fix. Upgrade and repeat contract tests.
PYSEC-2026-4406 / CVE-2026-120506 | orjson 3.13.0, unknown | Nested array serialization | Bound external inputs and isolate processing. No listed fix. Upgrade and repeat audit.

Resolved scanner entries included PYSEC-2026-2447 / CVE-2025-69872 in DiskCache, GHSA-3924-r96c-gp9w in minimatch, GHSA-82fw-gwwq-j7x9 and GHSA-qxg6-89mg-rqv8 in the Vitest mocker and GHSA-5gmw-xhrv-c9v3 and GHSA-85c8-ppgw-ccpr in tinypool. Continue to keep DVC caches private.

## Runtime images

All three Linux images built locally using pinned base digests, security updates and non-root runtime users. Build-only npm was removed from the web runtime. Mounting uv only during installation removed the two API runtime copies of the zip and networking advisories, including CVE-2026-115905. The local deploy scripts now invoke installed binaries directly. The final image inventories are CycloneDX. CI uploads inventory and image ID files, even when the scan fails.

Image | Critical | High | Medium | Low | Unknown | SBOM components
---|---:|---:|---:|---:|---:|---:
API | 2 | 75 | 175 | 121 | 19 | 518
Web | 1 | 9 | 100 | 89 | 14 | 111
MLflow | 2 | 75 | 170 | 119 | 19 | 198

[All 990 image findings](PHASE_15_IMAGE_FINDINGS.csv) record package, installed version, advisory, severity, fix availability, reachability, mitigation, blocker and next step. Counts are package occurrences across images. Five critical occurrences map to CVE-2023-45853 in zlib1g on all three and CVE-2025-7458 in libsqlite3-0 on API and MLflow. No fixed version was listed for the remaining critical or high entries. Do not infer application exploitability from a package match. No VEX exception has been granted. Keep images out of production, minimize filesystem and network access and compare supported replacement bases or vendor fixes before rescanning.

Local image manifest IDs

- API · 3a50c4f9df3faf8ddc5509b90c13f5ee5bfb078544ddb961b10ed23651b66c84
- Web · 783ed0d7ea732c61e75b35edcac938d6378df4f5999003065e67b6693b9cfad8
- MLflow · efa0e3e06883ae76630eb58cc742ab37f3f92d839a869c0219b25a64e6c89f83

## Reproduction and release policy

Use the locked project environment. Run the security and container workflows on a trusted branch with no production credentials. Use the commands in [.github/workflows/ci.yml](../../.github/workflows/ci.yml) and [container.yml](../../.github/workflows/container.yml). For local ledger reproduction, save Trivy image JSON as p15-api-final.json, p15-web-final.json and p15-mlflow-final.json in a private directory. Run `python scripts/phase15_findings.py DIRECTORY NEW_OUTPUT.csv`. Absolute dependency versions, scanner feeds and OS package updates may differ between runs.

Keep branch protection, reviewer assignment, staging approval and production credentials under owner control. Refuse deployment until the outstanding advisories and PR checks have been resolved. No secret-scanning exception other than the exact synthetic checksum fingerprint was added.
