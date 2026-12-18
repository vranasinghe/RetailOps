# Contributing to RetailOps

Start from a clean branch. Use the locked setup in [README](README.md) and review the [test matrix](docs/TESTING_STRATEGY.md). Keep sample inputs invented and reproducible. Never add downloaded sales, local databases, credentials, private model artifacts or capture traces. Check the Git diff before staging.

1. Describe a failing case and the expected decision or API response. Add a deterministic test. Keep splits chronological and test that changing future targets cannot affect earlier decisions.
2. For schema changes include an Alembic migration and test upgrade and rollback. Regenerate the public contract after API changes. For UI changes exercise keyboard access, narrow viewports and empty responses.
3. In PowerShell set `$env:PYTHONPATH='apps/api'` and run `uv run --frozen python -m scripts.portfolio19` to regenerate the synthetic replay and OpenAPI snapshot. Review changes to both files. Do not point this command at an external registry.
4. Run Ruff, mypy, relevant pytest groups, web lint, tests and production build. Include measured results and skipped checks in the PR. Record architecture trade-offs under docs/adr. Changes to deployment, licensing or protected data require owner review.

The repository has no confirmed public code license. Confirm contribution and distribution rights with the owner. Follow the [security process](SECURITY.md) for private reports.