"""Rolling-origin training, selection, and one locked-holdout evaluation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.forecasting.backtest import fold_frames, prepare_backtest
from ml.forecasting.baselines import (
    moving_average_predict,
    naive_predict,
    seasonal_naive_predict,
    tsb_predict,
    weekday_mean_predict,
)
from ml.forecasting.boosters import fit_lightgbm, fit_xgboost, predict_booster
from ml.forecasting.eda import write_dataset_charts, write_forecast_chart, write_validation_chart
from ml.forecasting.features import CategoryCodes, build_direct_rows, numeric_feature_columns
from ml.forecasting.metrics import grouped_rmsse, mean_metric, regression_metrics
from ml.forecasting.tuning import tune_boosters, tuning_settings

BASELINES = ("naive", "seasonal_naive", "moving_average", "weekday_mean", "tsb")
BOOSTERS = ("lightgbm", "xgboost")
CANDIDATES = BASELINES + BOOSTERS


def select_candidate(models: dict[str, dict[str, Any]]) -> str:
    """Lowest validation WAPE, then MAE. A tie stays with the simpler baseline.

    Only the families present in `models` are ranked, so older metrics without the
    newer baselines still select.
    """

    def ranking(name: str) -> tuple[float, float, str]:
        row = models[name]
        wape = row.get("wape")
        mae = row.get("mae")
        return (
            math.inf if wape is None else float(wape),
            math.inf if mae is None else float(mae),
            name,
        )

    baselines = [name for name in BASELINES if name in models]
    boosters = [name for name in BOOSTERS if name in models]
    if not baselines:
        raise ValueError("selection needs at least one baseline score")
    best_baseline = min(baselines, key=ranking)
    if not boosters:
        return best_baseline
    best_booster = min(boosters, key=ranking)
    if ranking(best_booster)[:2] < ranking(best_baseline)[:2]:
        return best_booster
    return best_baseline


def _score_frame(
    rows: pd.DataFrame, predicted: np.ndarray, history: pd.DataFrame
) -> dict[str, Any]:
    scored = rows.copy()
    scored["prediction"] = predicted
    metrics: dict[str, Any] = dict(regression_metrics(scored["target"].to_numpy(), predicted))
    metrics.update(grouped_rmsse(scored, history))
    by_horizon: dict[str, Any] = {}
    for horizon, part in scored.groupby("horizon", sort=True):
        horizon_metrics: dict[str, Any] = dict(
            regression_metrics(part["target"].to_numpy(), part["prediction"].to_numpy())
        )
        horizon_metrics.update(grouped_rmsse(part, history))
        by_horizon[str(int(horizon))] = horizon_metrics
    metrics["by_horizon"] = by_horizon
    by_category: dict[str, Any] = {}
    if "cat_id" in scored.columns:
        for category, part in scored.groupby("cat_id", sort=True):
            by_category[str(category)] = dict(
                regression_metrics(part["target"].to_numpy(), part["prediction"].to_numpy())
            )
    metrics["by_category"] = by_category
    return metrics


def _predict(
    name: str,
    rows: pd.DataFrame,
    history: pd.DataFrame,
    seasonal_period: int,
    model: Any | None,
) -> np.ndarray:
    if name == "naive":
        return naive_predict(rows)
    if name == "seasonal_naive":
        return seasonal_naive_predict(rows, history, seasonal_period)
    if name == "moving_average":
        return moving_average_predict(rows)
    if name == "weekday_mean":
        return weekday_mean_predict(rows, history)
    if name == "tsb":
        return tsb_predict(rows, history)
    if model is None:
        raise ValueError(f"{name} requires a fitted model")
    return predict_booster(model, rows.loc[:, numeric_feature_columns()])


def _average(fold_metrics: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for name in CANDIDATES:
        rows = [fold["models"][name] for fold in fold_metrics]
        summary[name] = {
            "mae": mean_metric(rows, "mae"),
            "rmse": mean_metric(rows, "rmse"),
            "wape": mean_metric(rows, "wape"),
            "rmsse": mean_metric(rows, "rmsse"),
            "forecast_bias": mean_metric(rows, "forecast_bias"),
            "n": int(sum(int(row["n"]) for row in rows)),
            "rmsse_undefined_series": int(sum(int(row["rmsse_undefined_series"]) for row in rows)),
        }
        horizons = sorted({key for row in rows for key in row["by_horizon"]})
        summary[name]["by_horizon"] = {
            horizon: {
                "mae": mean_metric([row["by_horizon"][horizon] for row in rows], "mae"),
                "rmse": mean_metric([row["by_horizon"][horizon] for row in rows], "rmse"),
                "wape": mean_metric([row["by_horizon"][horizon] for row in rows], "wape"),
                "rmsse": mean_metric([row["by_horizon"][horizon] for row in rows], "rmsse"),
                "forecast_bias": mean_metric(
                    [row["by_horizon"][horizon] for row in rows], "forecast_bias"
                ),
            }
            for horizon in horizons
        }
        categories = sorted({key for row in rows for key in row.get("by_category", {})})
        summary[name]["by_category"] = {
            category: {
                "wape": mean_metric([row["by_category"][category] for row in rows], "wape"),
                "mae": mean_metric([row["by_category"][category] for row in rows], "mae"),
            }
            for category in categories
        }
    return summary


def cross_validate(
    history: pd.DataFrame,
    *,
    horizons: list[int],
    n_folds: int,
    min_history_days: int,
    seasonal_period: int,
    lightgbm_params: dict[str, Any],
    xgboost_params: dict[str, Any],
    holdout_start: str | None,
) -> dict[str, Any]:
    """Score every candidate on rolling origins. This function does not open a holdout file."""
    if holdout_start is not None and pd.to_datetime(history["date"]).max() >= pd.Timestamp(
        holdout_start
    ):
        raise ValueError("cross_validate received locked holdout dates")
    backtest = prepare_backtest(
        history,
        horizons=horizons,
        n_folds=n_folds,
        min_history_days=min_history_days,
        holdout_start=holdout_start,
    )
    observed = backtest.observed
    features = numeric_feature_columns()
    fold_metrics: list[dict[str, Any]] = []
    for fold in backtest.folds:
        train, valid = fold_frames(backtest, fold)
        target = train["target"].to_numpy(dtype=float)
        fitted = {
            "lightgbm": fit_lightgbm(train.loc[:, features], target, lightgbm_params),
            "xgboost": fit_xgboost(train.loc[:, features], target, xgboost_params),
        }
        visible = observed.loc[observed["date"] <= fold.origin]
        model_metrics: dict[str, Any] = {}
        for name in CANDIDATES:
            predicted = _predict(name, valid, visible, seasonal_period, fitted.get(name))
            model_metrics[name] = _score_frame(valid, predicted, visible)
        fold_metrics.append(
            {
                "fold_id": fold.fold_id,
                "origin": fold.origin.date().isoformat(),
                "validation_end": fold.validation_end.date().isoformat(),
                "models": model_metrics,
            }
        )
    return {
        "folds": [
            {
                "fold_id": fold["fold_id"],
                "origin": fold["origin"],
                "validation_end": fold["validation_end"],
            }
            for fold in fold_metrics
        ],
        "models": _average(fold_metrics),
        "fold_metrics": fold_metrics,
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    return value


def refit_selected(
    history: pd.DataFrame,
    winner: str,
    *,
    horizons: list[int],
    seasonal_period: int,
    lightgbm_params: dict[str, Any],
    xgboost_params: dict[str, Any],
) -> tuple[CategoryCodes, Any | None]:
    """Fit the chosen candidate on every pre-holdout label."""
    observed = history.copy()
    observed["date"] = pd.to_datetime(observed["date"])
    codes = CategoryCodes.fit(observed)
    if winner in BASELINES:
        return codes, None
    rows = build_direct_rows(
        observed,
        horizons=horizons,
        calendar=observed,
        codes=codes,
        sales_for_targets=observed,
    )
    features = rows.loc[:, numeric_feature_columns()]
    target = rows["target"].to_numpy(dtype=float)
    params = lightgbm_params if winner == "lightgbm" else xgboost_params
    model = (
        fit_lightgbm(features, target, params)
        if winner == "lightgbm"
        else fit_xgboost(features, target, params)
    )
    return codes, model


def evaluate_holdout(
    history: pd.DataFrame,
    holdout: pd.DataFrame,
    winner: str,
    model: Any | None,
    codes: CategoryCodes,
    *,
    horizons: list[int],
    seasonal_period: int,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Score the already chosen model. `holdout` is the locked window."""
    observed = history.copy()
    observed["date"] = pd.to_datetime(observed["date"])
    future = holdout.copy()
    future["date"] = pd.to_datetime(future["date"])
    origin = pd.Timestamp(observed["date"].max())
    if future["date"].min() <= origin:
        raise ValueError("holdout overlaps the training history")
    calendar = pd.concat([observed, future], ignore_index=True)
    rows = build_direct_rows(
        observed,
        horizons=horizons,
        calendar=calendar,
        codes=codes,
        sales_for_targets=future,
        origins=[origin],
    )
    predicted = _predict(winner, rows, observed, seasonal_period, model)
    metrics = _score_frame(rows, predicted, observed)
    predictions = rows.loc[
        :, ["item_id", "store_id", "origin_date", "target_date", "horizon", "target"]
    ].copy()
    predictions["prediction"] = predicted
    predictions["model"] = winner
    return metrics, predictions


def save_model(winner: str, model: Any | None, output_dir: Path, seasonal_period: int) -> str:
    output_dir.mkdir(parents=True, exist_ok=True)
    if winner == "lightgbm" and model is not None:
        path = output_dir / "model.txt"
        model.booster_.save_model(path)
        return path.name
    if winner == "xgboost" and model is not None:
        path = output_dir / "model.json"
        model.save_model(path)
        return path.name
    path = output_dir / "model.json"
    path.write_text(
        json.dumps({"model": winner, "seasonal_period": seasonal_period}, indent=2),
        encoding="utf-8",
    )
    return path.name


class ProbeFailed(RuntimeError):
    """The small run did not produce a finite score, so the larger run did not start."""


def _require_finite_probe(probe: dict[str, Any]) -> None:
    for name in CANDIDATES:
        mae = probe["models"][name].get("mae")
        if mae is None or not math.isfinite(float(mae)):
            raise ProbeFailed(f"{name} probe MAE is not finite")


def validate_candidates(
    history: pd.DataFrame,
    *,
    config: dict[str, Any],
    dataset: dict[str, Any],
    figure_dir: Path,
) -> dict[str, Any]:
    """Probe, then the configured rolling-origin run. The holdout file is not read."""
    label = f"{dataset['source']} {dataset['profile']} {dataset['dataset_version']}"
    charts = write_dataset_charts(history, figure_dir, label)
    probe_config = config["probe"]
    min_history_days = int(config["min_history_days"])
    seasonal_period = int(config["seasonal_period"])
    holdout_start = dataset.get("holdout_start")
    holdout_value = None if holdout_start is None else str(holdout_start)
    probe = cross_validate(
        history,
        horizons=[int(value) for value in probe_config["horizons"]],
        n_folds=int(probe_config["n_folds"]),
        min_history_days=min_history_days,
        seasonal_period=seasonal_period,
        lightgbm_params={**config["lightgbm"], "n_estimators": int(probe_config["n_estimators"])},
        xgboost_params={**config["xgboost"], "n_estimators": int(probe_config["n_estimators"])},
        holdout_start=holdout_value,
    )
    _require_finite_probe(probe)
    tuning = None
    effective = dict(config)
    settings = tuning_settings(config)
    if settings is not None:
        tuning = tune_boosters(
            history, config=config, settings=settings, holdout_start=holdout_value
        )
        for family, record in tuning["families"].items():
            effective[family] = dict(record["params"])
        effective["tuned_families"] = sorted(tuning["families"])
        effective["tuning_summary"] = {
            family: {
                "best_wape": record["best_wape"],
                "n_complete": record["n_complete"],
                "n_pruned": record["n_pruned"],
            }
            for family, record in tuning["families"].items()
        }
    full = cross_validate(
        history,
        horizons=[int(value) for value in config["horizons"]],
        n_folds=int(config["n_folds"]),
        min_history_days=min_history_days,
        seasonal_period=seasonal_period,
        lightgbm_params=dict(effective["lightgbm"]),
        xgboost_params=dict(effective["xgboost"]),
        holdout_start=holdout_value,
    )
    winner = select_candidate(full["models"])
    return {
        "label": label,
        "charts": charts,
        "probe": probe,
        "tuning": tuning,
        "config": effective,
        "full": full,
        "winner": winner,
    }


def finish_selected(
    history: pd.DataFrame,
    holdout: pd.DataFrame,
    prepared: dict[str, Any],
    *,
    config: dict[str, Any],
    dataset: dict[str, Any],
    output_dir: Path,
    figure_dir: Path,
) -> dict[str, Any]:
    """Refit the winner and score the locked holdout once.

    When `validate_candidates` tuned the boosters, `prepared["config"]` holds the
    tuned parameters and is used here in place of `config`.
    """
    config = dict(prepared.get("config", config))
    winner = str(prepared["winner"])
    codes, model = refit_selected(
        history,
        winner,
        horizons=[int(value) for value in config["horizons"]],
        seasonal_period=int(config["seasonal_period"]),
        lightgbm_params=dict(config["lightgbm"]),
        xgboost_params=dict(config["xgboost"]),
    )
    holdout_metrics, predictions = evaluate_holdout(
        history,
        holdout,
        winner,
        model,
        codes,
        horizons=[int(value) for value in config["horizons"]],
        seasonal_period=int(config["seasonal_period"]),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact = save_model(winner, model, output_dir, int(config["seasonal_period"]))
    predictions.to_parquet(output_dir / "holdout_predictions.parquet", index=False)
    charts = dict(prepared["charts"])
    charts["validation_wape"] = write_validation_chart(
        prepared["full"]["models"], figure_dir, str(prepared["label"])
    )
    charts["holdout_forecast"] = write_forecast_chart(
        predictions, figure_dir, f"{prepared['label']} / {winner}"
    )
    comparison = ["model,mae,rmse,wape,rmsse,forecast_bias"]
    for name, row in prepared["full"]["models"].items():
        comparison.append(
            ",".join(
                [
                    name,
                    "" if row["mae"] is None else str(row["mae"]),
                    "" if row["rmse"] is None else str(row["rmse"]),
                    "" if row["wape"] is None else str(row["wape"]),
                    "" if row["rmsse"] is None else str(row["rmsse"]),
                    "" if row["forecast_bias"] is None else str(row["forecast_bias"]),
                ]
            )
        )
    (output_dir / "validation_comparison.csv").write_text(
        "\n".join(comparison) + "\n", encoding="utf-8"
    )
    report = {
        "dataset": dataset,
        "strategy": (
            "Direct forecasts for horizons 7, 14, and 28. "
            "Features use sales at or before the origin."
        ),
        "selection_rule": (
            "Lowest mean validation WAPE, then MAE. Equal scores stay with the simpler baseline."
        ),
        "probe": {"folds": prepared["probe"]["folds"], "models": prepared["probe"]["models"]},
        "validation": {
            "folds": prepared["full"]["folds"],
            "models": prepared["full"]["models"],
        },
        "selected_model": winner,
        "tuning": prepared.get("tuning"),
        "holdout": holdout_metrics,
        "artifact": artifact,
        "charts": charts,
        "config": config,
    }
    payload = _jsonable(report)
    if not isinstance(payload, dict):
        raise TypeError("metrics payload must be an object")
    (output_dir / "metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (output_dir / "config.json").write_text(
        json.dumps(_jsonable(config), indent=2), encoding="utf-8"
    )
    if prepared.get("tuning") is not None:
        (output_dir / "tuning.json").write_text(
            json.dumps(_jsonable(prepared["tuning"]), indent=2), encoding="utf-8"
        )
    return payload
