# Risk register

**Status:** Open as of Milestone 00. No mitigations that require code have been applied.  
**Date:** 2026-11-30  
**Scale:** Likelihood and impact are Low, Medium, or High as engineering judgment, not as measured frequencies.

| ID | Risk | L | I | Mitigation | Owner milestone | Status |
|---|---|---|---|---|---|---|
| R-01 | Workspace is under OneDrive. Sync locks files and breaks Docker mounts and Git. | High | High | Keep the repo outside OneDrive before Compose, or disable sync on the folder. Operator decision. | 01 | Open |
| R-02 | Python 3.13 wheels missing for LightGBM 4.7.0 or XGBoost 3.4.1. | Medium | High | Fallback to Python 3.12. Do not compile from source as the default. | 01 | Open |
| R-03 | PostgreSQL 19 is new and untested with MLflow 3.18 and Prefect 3.9. | Medium | Medium | Pin PostgreSQL 18.7. | 01 | Accepted via ADR-0003 |
| R-04 | MinIO community edition is archived and the Docker Hub image is gone. | High | High | File-backed MLflow artifacts first. Choose a maintained S3 server in Milestone 04. | 04 | Open |
| R-05 | M5 files cannot be redistributed and are not on disk. | High | Medium | Synthetic fixture for CI. Manual ingest only after the operator downloads legally. | 02 | Open |
| R-06 | Published M5 dates or column names differ from the downloaded file. | Medium | Medium | Milestone 02 amends the dataset strategy from the file before feature work. | 02 | Open |
| R-07 | Temporal leakage through rolling windows or future prices. | Medium | High | Shifted features, shared feature function, failing tests. | 03 | Open |
| R-08 | Holdout used for tuning, which makes the report circular. | Medium | High | Splitter refuses dates after `d_1913` for selection. | 03 | Open |
| R-09 | Intermittent zeros inflate WAPE or crash RMSSE. | High | Medium | Defined zero-denominator behavior and a separate all-zero series report. | 03 | Open |
| R-10 | Prefect minor upgrade breaks flows because 3.x is not strict SemVer. | Medium | Medium | Pin 3.9.5. Upgrade only with release-note review. | 05 | Open |
| R-11 | Drift alert auto-deploys a weak model. | Low | High | Approval gate. Drift creates a request only. ADR-0010. | 04 | Accepted as design |
| R-12 | Untrusted pickle upload executes code. | Medium | High | No user-supplied model upload. Load only store artifacts with a checksum. | 04 | Open |
| R-13 | Cookie auth without CSRF on a browser dashboard. | Medium | High | HttpOnly session plus CSRF token. | 06 | Open |
| R-14 | Demo passwords land in a public branch. | Medium | High | Seed from env. `.env` gitignored. Secret scan. | 01 | Open |
| R-15 | Prometheus cardinality from product ids. | Medium | Medium | Route-level labels only. | 07 | Open |
| R-16 | Evidently flags seasonal change as drift. | High | Medium | Store windows and weekday mix. Do not call it concept drift. | 07 | Open |
| R-17 | Replay leaks future actuals into features. | Medium | High | Queries constrained to the replay clock. Test with a fixture. | 07 | Open |
| R-18 | Inventory screen implies real savings from synthetic stock. | Medium | High | Label synthetic. Return insufficient-data when inputs are absent. | 06 | Open |
| R-19 | Laptop RAM cannot run the full compose file. | Medium | Medium | Profiles. Core profile is the default command. | 01 | Open |
| R-20 | Next.js 16 on Node.js 26 fails at build. | Medium | Low | Node.js 24.22.3 pin. | 01 | Accepted via ADR-0009 |
| R-21 | Pandas 3 breaks a snippet copied from a pandas 2 tutorial. | Medium | Medium | Tests on the feature builder. No notebook is production code. | 03 | Open |
| R-22 | Dirty Git tree makes an MLflow run look reproducible. | Medium | Medium | Tag `git_dirty=true`. | 04 | Open |
| R-23 | OneDrive path contains a space (`RetailOps AI`). Scripts break if unquoted. | Medium | Low | Quote paths. Prefer a space-free path if the operator relocates. | 01 | Open |
| R-24 | Scoring the project as production-ready without evidence. | Medium | High | Milestone reports use PASS only when criteria have command output. | All | Open |
| R-25 | WRMSSE implemented incorrectly and compared with the M5 leaderboard. | Low | High | WRMSSE stays off until weights are tested. No leaderboard claim. | 09 | Open |
| R-26 | The shell `python` is 3.14.3 while the project pin is 3.12. A bare pytest run would leave the supported runtime. | High | Medium | `requires-python` is `>=3.12,<3.13`. Use `uv run`. CI sets Python 3.12. | 01 | Mitigated for the foundation |
| R-27 | Laptop uv is 0.10.8 and CI setup-uv is v10.4.0, so the lockfile may be resolved by a newer uv in CI. | Medium | Medium | Commit `uv.lock` only when a commit is authorized, and re-run `uv sync --frozen` on the CI uv before relying on it. | 01 | Open |

## Unresolved decisions

| ID | Decision | Needed by | Current leaning |
|---|---|---|---|
| D-01 | Move the project out of OneDrive? | Before Docker in Milestone 01 | Yes, if the operator agrees. Not done in Milestone 00. |
| D-02 | Initialize Git and commit Milestone 00? | When the operator asks | No commit until asked. |
| D-03 | Which maintained S3 server replaces MinIO? | Milestone 04 | Undecided. Constraints are in ADR-0005. |
| D-04 | UUID v7 versus database `uuid` default? | First migration | Pick one in Milestone 01 and keep it. |
| D-05 | Argon2 library package name and pin? | Milestone 06 | Argon2id. Package chosen from PyPI at that milestone. |
| D-06 | Does the operator already have the M5 files? | Milestone 02 | Unknown. Not searched outside the workspace. |
| D-07 | Single origin via Nginx in the demo? | Milestone 01 or 08 | Next.js dev proxy first. Nginx only if the demo needs one port. |
| D-08 | Adopt PostgreSQL 19 after a smoke test? | After Milestone 04 | Stay on 18.7 until then. |

## Threat sketch

A full threat model document is Milestone 06/09 work. The abuses the design must resist:

| Threat | Control |
|---|---|
| Unauthorized promotion or pipeline start | Server-side roles. Audit row. |
| Dataset poisoning | Checksums, validation outcomes, quarantine, no train on `FAIL`. |
| Artifact tampering | Checksum before load. No arbitrary pickle upload. |
| Credential exposure | Env files untracked. Logs without secrets. Localhost binds for admin UIs. |
| Unauthorized pipeline execution | Auth plus idempotency. Retrain concurrency limit. |
| Denial of service | Body size limit, job queue, rate limit on login and job creation. |
| Cross-user data access | Single-tenant MVP. Still scope queries by role. |

Residual risk after the MVP: one machine, no external penetration test, demo users, and self-signed or HTTP localhost. Those limits stay visible in the security document. They are not described as an enterprise certification.
