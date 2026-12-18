"""Persistent Optuna smoke/development experiments on pre-selection dates."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import lightgbm
import numpy as np
import optuna

from ml.forecasting.phase12.design import Fold
from ml.forecasting.phase12.models import predict
from ml.forecasting.phase12.tracking import Ledger, write
from ml.forecasting.tuning import _ranges, _suggest


def optimize(root: Path, ledger: Ledger, folds: list[Fold], base: dict[str, Any]) -> dict[str, Any]:
    cfg = ledger.meta["config"]
    space = _ranges("lightgbm", cfg["search"])
    allowed = {
        "learning_rate",
        "num_leaves",
        "max_depth",
        "n_estimators",
        "min_child_samples",
        "feature_fraction",
        "bagging_fraction",
        "reg_alpha",
        "reg_lambda",
    }
    if (
        set(cfg["search"]) != allowed
        or not 1 <= cfg["trials"] <= 100
        or cfg["timeout_seconds"] <= 0
    ):
        raise ValueError("invalid search space or trial budget")
    # Optuna formats URLs as templates, including braces in Windows temporary paths.
    path = (root / "studies.sqlite").as_posix().replace("{", "{{").replace("}", "}}")
    storage = "sqlite:///" + path
    study = optuna.create_study(
        storage=storage,
        study_name=ledger.identity,
        load_if_exists=True,
        direction="minimize",
        sampler=optuna.samplers.TPESampler(seed=cfg["seed"], n_startup_trials=3),
        pruner=optuna.pruners.MedianPruner(n_startup_trials=2, n_warmup_steps=0),
    )
    if len(study.trials) > cfg["trials"]:
        raise ValueError("existing study exceeds requested trial budget")
    deadline = time.monotonic() + cfg["timeout_seconds"]

    def objective(trial: optuna.Trial) -> float:
        params = {**base, **_suggest(trial, space)}
        losses = []
        for step, fold in enumerate(folds):
            if time.monotonic() > deadline:
                raise optuna.TrialPruned("time budget")
            try:
                rows, model, elapsed = predict("tuned_lightgbm", fold, params)
            except (ValueError, lightgbm.basic.LightGBMError) as exc:
                trial.set_user_attr("error", str(exc)[:250])
                raise
            ledger.record(
                f"trial{trial.number}", "tuned_lightgbm", fold, params, rows, model, elapsed
            )
            trial.set_user_attr(f"run_{step}", ledger.records[-1]["run_id"])
            losses.append(float((rows.prediction - rows.target).abs().mean()))
            trial.report(float(np.mean(losses)), step)
            if step + 1 < len(folds) and trial.should_prune():
                raise optuna.TrialPruned()
        return float(np.mean(losses))

    remaining = max(0, cfg["trials"] - len(study.trials))
    if remaining and study.trials:
        # Restarting a seeded sampler at trial zero would repeat startup suggestions.
        study = optuna.load_study(
            study_name=ledger.identity,
            storage=storage,
            sampler=optuna.samplers.TPESampler(
                seed=cfg["seed"] + len(study.trials), n_startup_trials=3
            ),
            pruner=study.pruner,
        )
    if remaining:
        study.optimize(
            objective,
            n_trials=remaining,
            timeout=cfg["timeout_seconds"],
            n_jobs=1,
            catch=(ValueError, lightgbm.basic.LightGBMError),
        )
    write(
        ledger.out / "trials.json",
        [
            dict(
                number=t.number,
                state=t.state.name,
                params=t.params,
                value=t.value,
                metadata=t.user_attrs,
            )
            for t in study.trials
        ],
    )
    if not any(t.state == optuna.trial.TrialState.COMPLETE for t in study.trials):
        raise RuntimeError("no completed trial")
    return {**base, **study.best_params}
