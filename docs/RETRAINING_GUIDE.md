# Retraining guide

**Date:** 2026-11-30, P08 section updated 2026-12-14

## Automatic request

Sustained drift stores a request. Phase 07 observed one window as `not_sustained` and a second as `requested` with `changes_champion` false. The file-backed alias stayed version 3. A second automatic request inside 24 hours returned `cooldown`. An already running row returned `active_run`. A manual override stored `requested`.

## Prefect P08

`p08-retraining` requires a request id and a tracking store. It checks the dataset again, rebuilds the feature summary, and then trains:

1. `retrain-candidate` runs the rolling-origin validation and the holdout for every family in the model config, the same way P04 does.
2. Every family is logged to MLflow and registered as a new version. Each version carries the dataset version and `parent_champion_version`.
3. The selected family goes through `configs/registry/acceptance.yaml`. The `improvement` gate compares its validation WAPE with the WAPE stored on the current champion. `folds_exclude_holdout` is computed from the fold dates, not assumed.
4. A passing candidate gets the `challenger` alias and an approval row with decision `pending_approval`. A failing one is recorded as `rejected`.
5. The champion alias is read before and after. If it moved, the task fails.

The flow does not call `approve` and does not call deployment. A second start while a row is `running` returns that row. Without `--tracking-uri` the flow refuses before any fit.

```powershell
uv run python -m pipelines.cli --database data/pipelines/runs.sqlite retrain --data-root data --dataset-version <version> --key retrain-1 --request-id request-1 --tracking-uri sqlite:///data/mlflow/tracking.sqlite
```

`test_retraining_trains_and_gates_against_the_champion` gives a champion a WAPE of 0 so no candidate can beat it. The retrained candidate is registered, the `improvement` gate fails, the decision is `rejected`, and the champion stays where it was.

## Quality gates

`configs/registry/acceptance.yaml` is applied by P05 and by the tracking publisher. A candidate worse than seasonal naive is rejected and does not receive `champion`. A failed dataset outcome does not promote. Those gates were tested. They do not run Optuna.

## Human step

A new champion still needs `approve` with a named approver, or an administrator activation. Neither is implied by a retraining request. Do not automate `approve` in a demonstration.
