# ADR-0002: Python 3.13 as the primary runtime

- **Status:** Superseded for the runtime pin by ADR-0011
- **Date:** 2026-11-30
- **Implementation status:** The 3.13 pin was not used. Phase 01 runs on Python 3.12.

## Context

On 30 November 2026 the scientific pins we intend to use set a hard floor:

- NumPy 2.5.5 requires Python `>=3.12` (PyPI).
- XGBoost 3.4.1 requires Python `>=3.12` (PyPI).
- FastAPI 0.165.0, SQLAlchemy 2.1.9, pandas 3.1.1, and scikit-learn 1.9.1 require Python `>=3.11`.
- Prefect 3.9.5 requires Python `>=3.11,<3.16`.

Python 3.15.2 is the newest stable release (9 October 2026, patch 25 October 2026). LightGBM 4.7.0 was published on 18 July 2026, before Python 3.15 existed. Wheel tags for that LightGBM release on Python 3.15 were not verified in this milestone.

## Decision

Pin the project to **Python 3.13** for the first lockfile.

Milestone 01 must confirm that CPython 3.13 wheels exist for LightGBM 4.7.0, XGBoost 3.4.1, NumPy 2.5.5, pandas 3.1.1, pyarrow 26.0.1, and scikit-learn 1.9.1 on Windows amd64 and on the Linux image used by Docker. If a required wheel is missing, the fallback is the newest Python 3.12 patch that has those wheels. Python 3.15 is out of scope until that wheel matrix is green.

Use `uv` 0.13.10 to create the environment and the lockfile.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Python 3.15.2 | Newest release, but the July 2026 LightGBM build predates it. Unverified wheels would block Milestone 01. |
| Python 3.14 | Still in bugfix status and acceptable later. 3.13 has a longer wheel history for this stack. |
| Python 3.12 | Meets the NumPy and XGBoost floor. Kept as the explicit fallback, not the primary pin. |
| Python 3.11 or 3.10 | Rejected by NumPy 2.5.5 and XGBoost 3.4.1. Prefect 3.9 also dropped 3.10. |

## Consequences

- Docker and CI use the same minor version.
- A failed wheel check is a Milestone 01 blocker, not a silent upgrade to 3.15.
- Source builds of LightGBM or XGBoost are not the default path.
