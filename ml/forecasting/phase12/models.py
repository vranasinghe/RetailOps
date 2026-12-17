"""Fit and score benchmark candidates without touching any serving alias."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd

from ml.forecasting import baselines
from ml.forecasting.boosters import fit_lightgbm, fit_xgboost
from ml.forecasting.phase12.demand import constrain
from ml.forecasting.phase12.design import COLUMNS, Fold

BASE = ("naive", "moving_average", "seasonal_naive", "weekday_mean", "croston", "sba", "tsb")
MODELS = (*BASE, "lightgbm", "xgboost", "tuned_lightgbm")


def predict(
    name: str, fold: Fold, params: dict[str, Any], *, fitted: Any = None
) -> tuple[pd.DataFrame, Any, float]:
    start = time.perf_counter()
    train, test, hist = fold.train, fold.test, fold.history
    model = None
    if name in ("croston", "sba"):
        raw = test[name].to_numpy()
    elif name == "naive":
        raw = baselines.naive_predict(test)
    elif name == "moving_average":
        raw = baselines.moving_average_predict(test)
    elif name == "seasonal_naive":
        raw = baselines.seasonal_naive_predict(test, hist)
    elif name == "weekday_mean":
        raw = baselines.weekday_mean_predict(test, hist)
    elif name == "tsb":
        raw = baselines.tsb_predict(test, hist)
    elif name in MODELS:
        fit = fit_xgboost if name == "xgboost" else fit_lightgbm
        if fitted is None and train.empty:
            raise ValueError("no fitted model for inference")
        model = (
            fitted if fitted is not None else fit(train[COLUMNS], train.target.to_numpy(), params)
        )
        raw = model.predict(test[COLUMNS].astype(float))
    else:
        raise ValueError(name)
    values, _ = constrain(raw)
    cols = [
        "origin_date",
        "target_date",
        "horizon",
        "state_id",
        "store_id",
        "cat_id",
        "dept_id",
        "item_id",
        "target",
        "pattern",
        "volume",
        "adi",
        "cv2",
        "zero_fraction",
        "abs_scale",
        "sq_scale",
    ]
    scored = test[cols].assign(prediction=values, clipped=np.asarray(raw) < 0, model=name)
    return scored, model, time.perf_counter() - start


def choose(rows: pd.DataFrame) -> str:
    """Equal weight per observation. Prefer baselines on ties."""
    losses = (rows.target - rows.prediction).abs().groupby(rows.model).mean()
    if not set(BASE).intersection(losses.index) or not np.isfinite(losses).all():
        raise ValueError("selection requires valid baselines")
    return str(min(losses.index, key=lambda name: (losses[name], MODELS.index(name))))


def select(rows: pd.DataFrame) -> dict[str, str]:
    winners = {"default": choose(rows)}
    for pattern, g in rows.groupby("pattern"):
        if g.origin_date.nunique() >= 2:
            winners[str(pattern)] = choose(g)
    return winners


def route(rows: pd.DataFrame, policy: dict[str, str]) -> pd.DataFrame:
    use = rows.pattern.map(policy).fillna(policy["default"])
    selected = rows.loc[rows.model == use].copy()
    keys = ["origin_date", "horizon", "item_id", "store_id"]
    if selected.duplicated(keys).any() or len(selected) != len(rows.drop_duplicates(keys)):
        raise ValueError("incomplete routing")
    return selected.rename(columns={"model": "component"}).assign(model="routed")
