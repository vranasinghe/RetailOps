# Dataset documentation

**Date:** 2026-11-30

The operating dataset is documented in [docs/DATASET_STRATEGY.md](DATASET_STRATEGY.md), [docs/DATA_DICTIONARY.md](DATA_DICTIONARY.md), and [docs/DATA_CARD.md](DATA_CARD.md).

Profiles in code are `smoke`, `mvp`, `extended`, and `full`. Smoke is the only profile with a validated catalog version in this workspace: `b3e3c82959344c99`. The generator is `ml.ingestion.synthetic`. The command is `uv run python -m ml.ingestion.cli stage-smoke`.

M5 is the dataset named in the brief. It is not present. Calling the synthetic files M5 would be false.

The committed CI fixture is `tests/fixtures/ci/` with a README in that directory. `tests/test_ci_fixture.py` expects 45 transformed rows and one zero sale.
