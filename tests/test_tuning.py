"""Optuna tuning: a trial budget, a fixed seed, rolling-origin folds, and no holdout reads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from ml.forecasting.train import finish_selected, validate_candidates
from ml.forecasting.tuning import (
    TuningConfigError,
    tune_boosters,
    tuning_settings,
    with_tuning_overrides,
)
from ml.ingestion.catalog import IngestionReport
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.tracking.experiments import _flat_params
from ml.training_gate import load_training_frame


def _dataset(tmp_path: Path) -> tuple[Path, IngestionReport, pd.DataFrame]:
    root = tmp_path / "data"
    fixture = write_synthetic_fixture(root / "raw" / "synthetic")
    report = ingest(
        IngestRequest(
            data_root=root,
            profile="smoke",
            sales=fixture["sales"].relative_to(root),
            calendar=fixture["calendar"].relative_to(root),
            prices=fixture["prices"].relative_to(root),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )
    return root, report, load_training_frame(root, report)


def _config(*, enabled: bool = True, n_trials: int = 4) -> dict[str, Any]:
    tree = {"n_estimators": 5, "learning_rate": 0.1, "n_jobs": 1, "random_state": 42}
    return {
        "n_folds": 3,
        "horizons": [7, 14],
        "min_history_days": 28,
        "seasonal_period": 7,
        "probe": {"n_folds": 1, "horizons": [7], "n_estimators": 3},
        "lightgbm": {
            **tree,
            "num_leaves": 7,
            "min_child_samples": 1,
            "verbosity": -1,
            "force_col_wise": True,
            "deterministic": True,
        },
        "xgboost": {**tree, "max_depth": 3, "tree_method": "hist", "verbosity": 0},
        "tuning": {
            "enabled": enabled,
            "n_trials": n_trials,
            "timeout_seconds": None,
            "seed": 7,
            "n_folds": 2,
            "pruner_startup_trials": 1,
            "families": ["lightgbm", "xgboost"],
            "search_space": {
                "lightgbm": {
                    "learning_rate": {"type": "float", "low": 0.03, "high": 0.3, "log": True},
                    "num_leaves": {"type": "int", "low": 3, "high": 15},
                    "n_estimators": {"type": "int", "low": 3, "high": 12},
                },
                "xgboost": {
                    "learning_rate": {"type": "float", "low": 0.03, "high": 0.3, "log": True},
                    "max_depth": {"type": "int", "low": 2, "high": 5},
                    "n_estimators": {"type": "int", "low": 3, "high": 12},
                },
            },
        },
    }


def _tune(history: pd.DataFrame, report: IngestionReport, config: dict[str, Any]) -> dict[str, Any]:
    settings = tuning_settings(config)
    assert settings is not None
    return tune_boosters(
        history, config=config, settings=settings, holdout_start=report.holdout_start
    )


def test_tuning_is_off_unless_enabled() -> None:
    assert tuning_settings(_config(enabled=False)) is None
    config = _config()
    del config["tuning"]
    assert tuning_settings(config) is None


def test_the_same_seed_gives_the_same_trials(tmp_path: Path) -> None:
    _, report, history = _dataset(tmp_path)
    first = _tune(history, report, _config())
    second = _tune(history, report, _config())
    for family in ("lightgbm", "xgboost"):
        assert first["families"][family]["trials"] == second["families"][family]["trials"]
        assert first["families"][family]["best_params"] == second["families"][family]["best_params"]


def test_the_trial_budget_is_respected_and_every_trial_is_recorded(tmp_path: Path) -> None:
    _, report, history = _dataset(tmp_path)
    result = _tune(history, report, _config(n_trials=3))
    for family in ("lightgbm", "xgboost"):
        record = result["families"][family]
        assert len(record["trials"]) == 3
        assert {trial["state"] for trial in record["trials"]} <= {"COMPLETE", "PRUNED"}
        complete = [trial for trial in record["trials"] if trial["state"] == "COMPLETE"]
        assert record["best_wape"] == min(trial["value"] for trial in complete)
        space = _config()["tuning"]["search_space"][family]
        for name, value in record["best_params"].items():
            assert space[name]["low"] <= value <= space[name]["high"]
        # Fixed settings such as threads and seed come from the base config.
        assert record["params"]["n_jobs"] == 1
        assert record["params"]["random_state"] == 42
        assert record["params"]["n_estimators"] == record["best_params"]["n_estimators"]


def test_tuning_folds_end_before_the_locked_holdout(tmp_path: Path) -> None:
    root, report, history = _dataset(tmp_path)
    result = _tune(history, report, _config())
    assert report.holdout_start is not None
    for fold in result["folds"]:
        assert pd.Timestamp(fold["validation_end"]) < pd.Timestamp(report.holdout_start)
    assert report.parquet_holdout is not None
    leaked = pd.concat([history, pd.read_parquet(root / report.parquet_holdout)])
    with pytest.raises(ValueError, match="locked holdout"):
        _tune(leaked, report, _config())


@pytest.mark.parametrize(
    ("space", "message"),
    [
        ({"lightgbm": {"n_jobs": {"type": "int", "low": 1, "high": 8}}}, "n_jobs"),
        ({"lightgbm": {"random_state": {"type": "int", "low": 1, "high": 8}}}, "random_state"),
        ({"lightgbm": {"num_leaves": {"type": "choice", "low": 1, "high": 8}}}, "type"),
        ({"lightgbm": {"num_leaves": {"type": "int", "low": 9, "high": 8}}}, "low"),
        ({"catboost": {"depth": {"type": "int", "low": 1, "high": 8}}}, "catboost"),
    ],
)
def test_an_unsafe_search_space_is_refused(space: dict[str, Any], message: str) -> None:
    config = _config()
    config["tuning"]["search_space"] = space
    config["tuning"]["families"] = list(space)
    with pytest.raises(TuningConfigError, match=message):
        tuning_settings(config)


def test_a_zero_trial_budget_is_refused() -> None:
    config = _config(n_trials=0)
    with pytest.raises(TuningConfigError, match="n_trials"):
        tuning_settings(config)


def test_selection_and_refit_use_the_tuned_parameters(tmp_path: Path) -> None:
    root, report, history = _dataset(tmp_path)
    config = _config()
    dataset = {
        "dataset_version": report.dataset_version,
        "profile": report.profile,
        "source": report.source,
        "holdout_start": report.holdout_start,
    }
    prepared = validate_candidates(
        history, config=config, dataset=dataset, figure_dir=tmp_path / "figures"
    )
    tuning = prepared["tuning"]
    for family in ("lightgbm", "xgboost"):
        assert prepared["config"][family] == tuning["families"][family]["params"]
    # The caller's config is not changed in place.
    assert config["lightgbm"]["n_estimators"] == 5

    assert report.parquet_holdout is not None
    payload = finish_selected(
        history,
        pd.read_parquet(root / report.parquet_holdout),
        prepared,
        config=config,
        dataset=dataset,
        output_dir=tmp_path / "models",
        figure_dir=tmp_path / "figures",
    )
    assert payload["config"]["lightgbm"] == tuning["families"]["lightgbm"]["params"]
    assert payload["tuning"]["families"]["xgboost"]["best_wape"] is not None
    written = json.loads((tmp_path / "models" / "config.json").read_text(encoding="utf-8"))
    assert written["xgboost"] == tuning["families"]["xgboost"]["params"]
    assert (tmp_path / "models" / "tuning.json").is_file()

    logged = _flat_params("lightgbm", payload["config"])
    assert logged["tuned"] == "true"
    assert logged["num_leaves"] == str(tuning["families"]["lightgbm"]["params"]["num_leaves"])
    assert float(logged["tuning_best_wape"]) == pytest.approx(
        tuning["families"]["lightgbm"]["best_wape"]
    )
    assert _flat_params("naive", payload["config"])["tuned"] == "false"


def test_without_tuning_the_config_is_unchanged(tmp_path: Path) -> None:
    _, report, history = _dataset(tmp_path)
    config = _config(enabled=False)
    prepared = validate_candidates(
        history,
        config=config,
        dataset={
            "dataset_version": report.dataset_version,
            "profile": report.profile,
            "source": report.source,
            "holdout_start": report.holdout_start,
        },
        figure_dir=tmp_path / "figures",
    )
    assert prepared["tuning"] is None
    assert prepared["config"] == config


def test_command_line_overrides_turn_tuning_on_without_editing_the_file() -> None:
    base = _config(enabled=False, n_trials=20)
    tuned = with_tuning_overrides(base, enable=True, n_trials=5)
    assert tuned["tuning"]["enabled"] is True
    assert tuned["tuning"]["n_trials"] == 5
    assert base["tuning"]["enabled"] is False
    assert with_tuning_overrides(base, enable=False, n_trials=None) == base
    no_block = _config()
    del no_block["tuning"]
    with pytest.raises(TuningConfigError, match="search_space"):
        with_tuning_overrides(no_block, enable=True, n_trials=None)
