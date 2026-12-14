"""Shared fixtures. Tests do not read the workstation's own tracking store."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import mlflow
import pandas as pd
import pytest
from ml.forecasting.features import numeric_feature_columns
from ml.tracking.approvals import ApprovalStore
from ml.tracking.experiments import ensure_experiment, log_family_run
from ml.tracking.policy import AcceptancePolicy
from ml.tracking.registry import approve, register_logged_model, submit_candidate

ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = "retailops-demand"


@dataclass(frozen=True)
class ChampionStore:
    """A temporary MLflow store whose `champion` alias points at `version`."""

    uri: str
    version: str


def _history() -> pd.DataFrame:
    dates = pd.date_range("2011-01-29", periods=10, freq="D")
    return pd.DataFrame(
        {
            "item_id": ["FOODS_001"] * len(dates),
            "store_id": ["CA_1"] * len(dates),
            "date": dates,
            "unit_sales": [float(index % 3) for index in range(len(dates))],
        }
    )


def build_champion_store(root: Path, wape: float = 0.4) -> ChampionStore:
    """Log, gate, and approve one naive model so a real champion alias exists.

    `wape` is the validation WAPE recorded on the champion. The promotion gate
    compares a later candidate against it.
    """
    uri = f"sqlite:///{(root / 'tracking.sqlite').as_posix()}"
    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(uri)
    approvals = ApprovalStore(root / "approvals.sqlite")
    try:
        ensure_experiment(MODEL_NAME, str(root / "artifacts"))
        logged = log_family_run(
            family="naive",
            params={"n_folds": 2, "horizons": [7], "min_history_days": 28, "seasonal_period": 7},
            validation={"mae": 1.0, "rmse": 1.2, "wape": wape, "rmsse": 0.8, "forecast_bias": 0.1},
            holdout=None,
            tags={
                "dataset_version": "fixture",
                "dataset_checksum": "fixture",
                "git_commit": "unknown",
                "git_dirty": "true",
                "feature_pipeline_version": "phase03.1",
            },
            chart_dir=None,
            history=_history(),
            fitted=None,
            training_duration_seconds=0.1,
            code_paths=[str(ROOT / "ml")],
        )
        version = register_logged_model(
            model_name=MODEL_NAME,
            model_uri=logged["model_uri"],
            run_id=logged["run_id"],
            artifact_sha256=logged["artifact_sha256"],
            lineage={"model_family": "naive", "dataset_version": "fixture"},
            validation_wape=wape,
            category_wapes={"FOODS": wape},
        )
        policy = AcceptancePolicy.from_mapping(
            {
                "registered_model_name": MODEL_NAME,
                "feature_pipeline_version": "phase03.1",
                "allowed_dataset_outcomes": ["PASS", "PASS_WITH_WARNINGS"],
                "min_wape_improvement": 0.01,
                "critical_categories": ["FOODS"],
                "max_category_wape_regression": 0.05,
                "max_latency_p95_ms": 5000.0,
            }
        )
        report = submit_candidate(
            policy=policy,
            store=approvals,
            model_name=MODEL_NAME,
            version=version,
            run_id=logged["run_id"],
            dataset_version="fixture",
            dataset_checksum="fixture",
            dataset_outcome="PASS",
            feature_columns=numeric_feature_columns(),
            leakage_passed=True,
            contract_passed=True,
            serialization_passed=True,
            schema_passed=True,
            candidate_wape=wape,
            baseline_wape=wape + 1.0,
            folds_exclude_holdout=True,
            category_wapes={"FOODS": wape},
            latency_p95_ms=5.0,
            lockfile_matches=True,
            assign_challenger=True,
        )
        assert report.passed, report.as_dict()
        approve(MODEL_NAME, version, "fixture", approvals)
    finally:
        approvals.close()
        mlflow.set_tracking_uri(previous)
    return ChampionStore(uri=uri, version=str(version))


@pytest.fixture(scope="session")
def champion_store(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ChampionStore]:
    """A champion shared by tests that only read it. Do not register versions here."""
    yield build_champion_store(tmp_path_factory.mktemp("tracking"))
