"""Optuna tuning for the tree models, scored on rolling-origin folds only.

Each trial fits one family on every fold and reports the running mean WAPE after
each fold, so the median pruner can stop a poor trial early. The study uses a
seeded TPE sampler and one thread, so the same data and settings give the same
trials. The locked holdout is never read: history that reaches it is refused.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any

import optuna

from ml.forecasting.backtest import Backtest, fold_frames, prepare_backtest
from ml.forecasting.boosters import fit_lightgbm, fit_xgboost, predict_booster
from ml.forecasting.features import numeric_feature_columns
from ml.forecasting.metrics import regression_metrics

TUNABLE_FAMILIES = ("lightgbm", "xgboost")
# Threads and seeds stay fixed by the base config: tuning them would break the CPU
# budget or reproducibility rather than improve the model.
FIXED_PARAMS = frozenset({"n_jobs", "nthread", "random_state", "seed", "deterministic"})
PARAM_TYPES = ("int", "float")


class TuningConfigError(ValueError):
    """The tuning block in the training config is invalid."""


@dataclass(frozen=True)
class ParamRange:
    """One searched hyperparameter."""

    name: str
    kind: str
    low: float
    high: float
    log: bool = False


@dataclass(frozen=True)
class TuningSettings:
    """Budget, seed, folds, and search space for one tuning run."""

    n_trials: int
    timeout_seconds: float | None
    seed: int
    n_folds: int
    horizons: list[int]
    pruner_startup_trials: int
    families: tuple[str, ...]
    spaces: dict[str, tuple[ParamRange, ...]]


def _ranges(family: str, raw: Any) -> tuple[ParamRange, ...]:
    if not isinstance(raw, dict) or not raw:
        raise TuningConfigError(f"search_space.{family} must list at least one parameter")
    ranges: list[ParamRange] = []
    for name, spec in raw.items():
        if name in FIXED_PARAMS:
            raise TuningConfigError(f"{family}.{name} is fixed by the base config")
        if not isinstance(spec, dict):
            raise TuningConfigError(f"{family}.{name} must be a mapping")
        kind = str(spec.get("type", ""))
        if kind not in PARAM_TYPES:
            raise TuningConfigError(f"{family}.{name} type must be int or float")
        low, high = float(spec["low"]), float(spec["high"])
        if not low < high:
            raise TuningConfigError(f"{family}.{name} needs low < high")
        log = bool(spec.get("log", False))
        if log and low <= 0:
            raise TuningConfigError(f"{family}.{name} log range needs low > 0")
        ranges.append(ParamRange(str(name), kind, low, high, log))
    return tuple(ranges)


def tuning_settings(config: dict[str, Any]) -> TuningSettings | None:
    """Read `config["tuning"]`. None when the block is absent or disabled."""
    block = config.get("tuning")
    if not isinstance(block, dict) or not block.get("enabled", False):
        return None
    n_trials = int(block.get("n_trials", 0))
    if n_trials < 1:
        raise TuningConfigError("tuning.n_trials must be at least 1")
    families = tuple(str(name) for name in block.get("families", TUNABLE_FAMILIES))
    unknown = [name for name in families if name not in TUNABLE_FAMILIES]
    if unknown:
        raise TuningConfigError(f"cannot tune {', '.join(unknown)}")
    space = block.get("search_space", {})
    timeout = block.get("timeout_seconds")
    return TuningSettings(
        n_trials=n_trials,
        timeout_seconds=None if timeout is None else float(timeout),
        seed=int(block.get("seed", 42)),
        n_folds=int(block.get("n_folds", config["n_folds"])),
        horizons=[int(value) for value in block.get("horizons", config["horizons"])],
        pruner_startup_trials=int(block.get("pruner_startup_trials", 3)),
        families=families,
        spaces={family: _ranges(family, space.get(family)) for family in families},
    )


def with_tuning_overrides(
    config: dict[str, Any], *, enable: bool, n_trials: int | None
) -> dict[str, Any]:
    """Copy of `config` with tuning switched on from the command line."""
    if not enable:
        return config
    block = config.get("tuning")
    if not isinstance(block, dict) or "search_space" not in block:
        raise TuningConfigError("--tune needs a tuning.search_space block in the config")
    updated = {**block, "enabled": True}
    if n_trials is not None:
        updated["n_trials"] = n_trials
    return {**config, "tuning": updated}


def _suggest(trial: optuna.Trial, ranges: tuple[ParamRange, ...]) -> dict[str, Any]:
    chosen: dict[str, Any] = {}
    for item in ranges:
        if item.kind == "int":
            chosen[item.name] = trial.suggest_int(
                item.name, int(item.low), int(item.high), log=item.log
            )
        else:
            chosen[item.name] = trial.suggest_float(item.name, item.low, item.high, log=item.log)
    return chosen


def _fold_wape(family: str, params: dict[str, Any], backtest: Backtest, fold_index: int) -> float:
    train, valid = fold_frames(backtest, backtest.folds[fold_index])
    features = numeric_feature_columns()
    target = train["target"].to_numpy(dtype=float)
    fit = fit_lightgbm if family == "lightgbm" else fit_xgboost
    model = fit(train.loc[:, features], target, params)
    predicted = predict_booster(model, valid.loc[:, features])
    wape = regression_metrics(valid["target"].to_numpy(dtype=float), predicted)["wape"]
    return math.inf if wape is None else float(wape)


def _study(settings: TuningSettings) -> optuna.Study:
    return optuna.create_study(
        direction="minimize",
        sampler=optuna.samplers.TPESampler(seed=settings.seed),
        pruner=optuna.pruners.MedianPruner(
            n_startup_trials=settings.pruner_startup_trials, n_warmup_steps=0
        ),
    )


def _tune_family(
    family: str, base: dict[str, Any], backtest: Backtest, settings: TuningSettings
) -> dict[str, Any]:
    def objective(trial: optuna.Trial) -> float:
        params = {**base, **_suggest(trial, settings.spaces[family])}
        scores: list[float] = []
        for index in range(len(backtest.folds)):
            scores.append(_fold_wape(family, params, backtest, index))
            running = sum(scores) / len(scores)
            trial.report(running, step=index)
            if trial.should_prune():
                raise optuna.TrialPruned()
        return sum(scores) / len(scores)

    started = time.perf_counter()
    study = _study(settings)
    study.optimize(
        objective,
        n_trials=settings.n_trials,
        timeout=settings.timeout_seconds,
        n_jobs=1,
        gc_after_trial=True,
    )
    trials = [
        {
            "number": trial.number,
            "state": trial.state.name,
            "value": trial.value,
            "params": dict(trial.params),
            "folds_scored": len(trial.intermediate_values),
        }
        for trial in study.trials
    ]
    complete = [trial for trial in trials if trial["state"] == "COMPLETE"]
    if not complete:
        raise RuntimeError(f"no {family} tuning trial completed")
    best = study.best_trial
    best_value = math.inf if best.value is None else float(best.value)
    return {
        "best_params": dict(best.params),
        "best_wape": best_value if math.isfinite(best_value) else None,
        "params": {**base, **best.params},
        "trials": trials,
        "n_complete": len(complete),
        "n_pruned": sum(1 for trial in trials if trial["state"] == "PRUNED"),
        "duration_seconds": round(time.perf_counter() - started, 3),
    }


def tune_boosters(
    history: Any,
    *,
    config: dict[str, Any],
    settings: TuningSettings,
    holdout_start: str | None,
) -> dict[str, Any]:
    """Tune each configured family. Returns the trials and the merged parameters."""
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    backtest = prepare_backtest(
        history,
        horizons=settings.horizons,
        n_folds=settings.n_folds,
        min_history_days=int(config["min_history_days"]),
        holdout_start=holdout_start,
    )
    families = {
        family: _tune_family(family, dict(config[family]), backtest, settings)
        for family in settings.families
    }
    return {
        "objective": "mean validation WAPE over rolling-origin folds",
        "sampler": "TPESampler",
        "pruner": "MedianPruner",
        "seed": settings.seed,
        "n_trials": settings.n_trials,
        "timeout_seconds": settings.timeout_seconds,
        "horizons": settings.horizons,
        "folds": [
            {
                "fold_id": fold.fold_id,
                "origin": fold.origin.date().isoformat(),
                "validation_end": fold.validation_end.date().isoformat(),
            }
            for fold in backtest.folds
        ],
        "families": families,
    }
