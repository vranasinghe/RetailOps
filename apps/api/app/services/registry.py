"""Registry and tracking boundaries. Callers do not import MLflow client helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class ActivationError(RuntimeError):
    """Health verification failed. The previous champion stays in place."""


@dataclass(frozen=True)
class ModelVersion:
    name: str
    version: str
    aliases: tuple[str, ...]
    run_id: str


class RegistryGateway(Protocol):
    def champion_version(self, model_name: str) -> str | None: ...

    def list_versions(self, model_name: str) -> list[ModelVersion]: ...

    def verify_health(self, model_name: str, version: str) -> None: ...

    def promote(self, model_name: str, version: str) -> None: ...

    def load_champion(self, model_name: str) -> Any: ...


class TrackingGateway(Protocol):
    def list_experiments(self) -> list[dict[str, str]]: ...

    def list_runs(self, experiment_name: str, limit: int) -> list[dict[str, str]]: ...


class MlflowRegistry:
    """MLflow alias registry. Stage transition methods are not used."""

    def __init__(self, tracking_uri: str) -> None:
        self.tracking_uri = tracking_uri

    def champion_version(self, model_name: str) -> str | None:
        if not self.tracking_uri:
            return None
        from ml.tracking.registry import alias_version

        self._set_uri()
        return alias_version(model_name, "champion")

    def list_versions(self, model_name: str) -> list[ModelVersion]:
        if not self.tracking_uri:
            return []
        from mlflow.tracking import MlflowClient

        self._set_uri()
        client = MlflowClient(tracking_uri=self.tracking_uri)
        try:
            versions = client.search_model_versions(f"name='{model_name}'")
        except Exception:
            return []
        listed: list[ModelVersion] = []
        for version in versions:
            aliases = tuple(str(alias) for alias in getattr(version, "aliases", []) or [])
            listed.append(
                ModelVersion(
                    name=model_name,
                    version=str(version.version),
                    aliases=aliases,
                    run_id=str(getattr(version, "run_id", "")),
                )
            )
        return listed

    def verify_health(self, model_name: str, version: str) -> None:
        loaded = self._load_version(model_name, version)
        sample = _sample_frame()
        result = loaded.predict(sample)
        if result is None or len(result) != 1:
            raise ActivationError("health prediction did not return one row")

    def promote(self, model_name: str, version: str) -> None:
        from mlflow.tracking import MlflowClient

        self._set_uri()
        MlflowClient(tracking_uri=self.tracking_uri).set_registered_model_alias(
            model_name, "champion", version
        )

    def load_champion(self, model_name: str) -> Any:
        from ml.tracking.registry import load_checked

        self._set_uri()
        return load_checked(model_name, "champion")

    def load_version(self, model_name: str, version: str) -> Any:
        return self._load_version(model_name, version)

    def require_candidate(self, model_name: str, version: str) -> None:
        from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
        from mlflow.tracking import MlflowClient

        client = MlflowClient(tracking_uri=self.tracking_uri)
        candidate = client.get_model_version_by_alias(model_name, "challenger")
        tags = candidate.tags
        if (
            str(candidate.version) != version
            or tags.get("evaluation_status") != "pending_approval"
            or tags.get("feature_pipeline_version") != FEATURE_PIPELINE_VERSION
            or not tags.get("dataset_version")
            or not tags.get("dataset_checksum")
            or tags.get("evaluated_against") != (self.champion_version(model_name) or "none")
            or tags.get("test_status") != "passed"
            or tags.get("holdout_status") != "passed"
            or not candidate.run_id
            or client.get_run(candidate.run_id).info.status != "FINISHED"
        ):
            raise ActivationError("ineligible challenger")

    def _load_version(self, model_name: str, version: str) -> Any:
        from ml.tracking.registry import verified_version
        from mlflow.tracking import MlflowClient

        self._set_uri()
        client = MlflowClient(tracking_uri=self.tracking_uri)
        return verified_version(client.get_model_version(model_name, version))

    def _set_uri(self) -> None:
        import mlflow

        mlflow.set_tracking_uri(self.tracking_uri)


class MlflowTracking:
    def __init__(self, tracking_uri: str) -> None:
        self.tracking_uri = tracking_uri

    def list_experiments(self) -> list[dict[str, str]]:
        if not self.tracking_uri:
            return []
        from mlflow.tracking import MlflowClient

        client = MlflowClient(tracking_uri=self.tracking_uri)
        experiments = client.search_experiments()
        return [
            {"name": str(item.name), "experiment_id": str(item.experiment_id)}
            for item in experiments
        ]

    def list_runs(self, experiment_name: str, limit: int) -> list[dict[str, str]]:
        if not self.tracking_uri:
            return []
        from mlflow.tracking import MlflowClient

        client = MlflowClient(tracking_uri=self.tracking_uri)
        experiment = client.get_experiment_by_name(experiment_name)
        if experiment is None:
            return []
        runs = client.search_runs([experiment.experiment_id], max_results=limit)
        return [{"run_id": str(run.info.run_id), "status": str(run.info.status)} for run in runs]


def _sample_frame() -> Any:
    import pandas as pd
    from ml.forecasting.features import numeric_feature_columns

    row = {column: 0.0 for column in numeric_feature_columns()}
    row["lag_1"] = 1.0
    return pd.DataFrame([row])
