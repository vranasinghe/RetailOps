# Retraining guide

**Date:** 2026-11-30

## Automatic request

Sustained drift stores a request. Phase 07 observed one window as `not_sustained` and a second as `requested` with `changes_champion` false. The file-backed alias stayed version 3. A second automatic request inside 24 hours returned `cooldown`. An already running row returned `active_run`. A manual override stored `requested`.

## Prefect P08

`p08-retraining` requires a request id, checks the dataset again, and rebuilds the feature summary. It does not call `approve` and does not call deployment. A second start while a row is `running` returns that row.

## Quality gates

`configs/registry/acceptance.yaml` is applied by P05 and by the tracking publisher. A candidate worse than seasonal naive is rejected and does not receive `champion`. A failed dataset outcome does not promote. Those gates were tested. They do not run Optuna.

## Human step

A new champion still needs `approve` with a named approver, or an administrator activation. Neither is implied by a retraining request. Do not automate `approve` in a demonstration.
