# ADR-0011: Python 3.12 for the foundation runtime

- **Status:** Accepted
- **Date:** 2026-11-30
- **Supersedes:** The runtime pin in ADR-0002
- **Implementation status:** Active in Phase 01

## Context

ADR-0002 selected Python 3.13, with 3.12 as the fallback if wheels were missing. The Phase 01 authorization requires a Python 3.12 virtual environment. NumPy 2.5.5 and XGBoost 3.4.1 both require Python `>=3.12`, so 3.12 still meets the scientific floor. Those libraries are not installed in this phase.

On this machine, `python` on `PATH` is CPython 3.14.3. A CPython 3.12.13 install is already available to uv at `%APPDATA%\Roaming\uv\python\cpython-3.12.13-windows-x86_64-none\python.exe`. The installed uv is 0.10.8, which is older than the 0.13.10 surveyed on PyPI during Milestone 00.

## Decision

- `requires-python` is `>=3.12,<3.13`.
- `.python-version` is `3.12`.
- Local commands go through `uv run` so they do not pick up the default 3.14 interpreter.
- CI uses `astral-sh/setup-uv@v10.4.0` with `python-version: "3.12"`.
- Direct dependencies are declared in `pyproject.toml`. The lockfile is `uv.lock`.
- Phase 01 installs FastAPI, Pydantic, Uvicorn, psycopg, Pytest, Ruff, and Mypy. It does not install pandas, LightGBM, XGBoost, MLflow, or Prefect.

## Consequences

- A developer who runs `python -m pytest` with the system 3.14 interpreter is outside the supported path.
- Moving to 3.13 later requires a new ADR, a lockfile refresh, and a wheel check for the scientific stack.
- ADR-0002 remains the record of why 3.15 and 3.10 were rejected.
