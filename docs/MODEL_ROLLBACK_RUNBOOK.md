# Model rollback runbook

**Date:** 2026-11-30

## Current alias

Check the configured store before any change. For secure deployments use the [current procedure](operations/PHASE_17.md). The following example assumes the local SQLite URI.

```powershell
uv run python -c "from mlflow.tracking import MlflowClient; print(MlflowClient('sqlite:///data/mlflow/tracking.sqlite').get_model_version_by_alias('retailops-demand','champion').version)"
```

Use the tracking URI the API is actually using if it is not that file.

## What rollback means here

An administrator calls the rollback route with the deployment id the API returned from activation. The controller sets the alias back and refreshes the champion cache. A failed activation check promotes the previous version again without waiting for that call. Both behaviors were tested with `MemoryRegistry` in `test_failed_activation_restores_the_previous_champion`. The file-backed alias was not moved.

Prefect P09 will not roll back or activate. It fails and leaves the alias where it was.

## Steps when demo mode is off

1. Read the current champion version and write it down.
2. Confirm the target version's artifact checksum matches the recorded digest.
3. Call rollback as an administrator with the CSRF header.
4. Read the alias again. Stop if it is not the version you requested.
5. Score one origin with `load_checked` and confirm the alias is unchanged by that read. Phase 06 did this for version 3 and origin `2011-04-23`.

## Do not

- Do not run `publish` as a way to undo a promotion.
- Do not call rollback while `RETAILOPS_DEMO_MODE=true`. The middleware returns `demo_read_only`.
- Do not treat the Phase 06 memory-registry result as a live restore of version 3. That live restore has not been executed.
