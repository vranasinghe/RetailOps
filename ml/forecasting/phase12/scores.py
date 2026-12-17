"""Mean series scales, residual quantiles and 12-level bottom-up evaluation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ml.forecasting.phase12.demand import KEY, constrain

LEVELS = [
    [],
    ["state_id"],
    ["store_id"],
    ["cat_id"],
    ["dept_id"],
    ["state_id", "cat_id"],
    ["state_id", "dept_id"],
    ["store_id", "cat_id"],
    ["store_id", "dept_id"],
    ["item_id"],
    ["item_id", "state_id"],
    KEY,
]
QUANTILES = [0.1, 0.5, 0.9, 0.95]


def point(rows: pd.DataFrame) -> dict[str, Any]:
    if rows.empty or not np.isfinite(rows[["prediction", "target"]].to_numpy()).all():
        raise ValueError("metrics require finite observations and forecasts")
    errors = rows.prediction - rows.target
    denominator = rows.target.abs().sum()
    scales = (
        rows.assign(err=errors.abs(), square=errors**2)
        .groupby(["origin_date", *KEY])
        .agg(
            err=("err", "mean"),
            square=("square", "mean"),
            absolute=("abs_scale", "first"),
            quadratic=("sq_scale", "first"),
        )
    )
    mase = scales.err / scales.absolute.where(scales.absolute > 0)
    rmsse = np.sqrt(scales.square / scales.quadratic.where(scales.quadratic > 0))
    return dict(
        n=len(rows),
        mae=float(errors.abs().mean()),
        rmse=float(np.sqrt((errors**2).mean())),
        wape=float(errors.abs().sum() / denominator) if denominator else None,
        forecast_bias=float(errors.mean()),
        mase=float(mase.mean()) if mase.count() else None,
        rmsse=float(rmsse.mean()) if rmsse.count() else None,
        undefined_series=int(rmsse.isna().sum()),
    )


def breakdown(rows: pd.DataFrame) -> pd.DataFrame:
    records = []
    for model, frame in rows.groupby("model"):
        for dim in ["horizon", "store_id", "cat_id", "dept_id", "volume", "pattern", "origin_date"]:
            for label, part in frame.groupby(dim):
                records.append(dict(model=model, dimension=dim, group=str(label), **point(part)))
    return pd.DataFrame(records)


def correct(values: np.ndarray) -> tuple[np.ndarray, int, int]:
    if values.ndim != 2 or values.shape[1] != 4:
        raise ValueError("four quantiles required")
    crossings = int((np.diff(values, axis=1) < 0).any(axis=1).sum())
    clipped, count = constrain(values.ravel())
    return np.sort(clipped.reshape(values.shape), axis=1), crossings, count


def intervals(cal: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    residual = cal.assign(residual=cal.target - cal.prediction)
    offsets = residual.groupby("horizon").residual.quantile(QUANTILES).unstack()
    q, cross, clips = correct(
        test.prediction.to_numpy()[:, None] + offsets.loc[test.horizon, QUANTILES].to_numpy()
    )
    result = test.copy()
    if "target" not in result:
        for i, tau in enumerate(QUANTILES):
            result[f"p{int(tau * 100)}"] = q[:, i]
        return result, dict(crossing_rows=cross, quantile_clips=clips)
    truth = result.target.to_numpy()
    info: dict[str, Any] = dict(
        crossing_rows=cross,
        quantile_clips=clips,
        coverage80=float(np.mean((truth >= q[:, 0]) & (truth <= q[:, 2]))),
        mean_width80=float(np.mean(q[:, 2] - q[:, 0])),
    )
    info["coverage_gap"] = info["coverage80"] - 0.8
    for i, tau in enumerate(QUANTILES):
        name = f"p{int(tau * 100)}"
        result[name] = q[:, i]
        delta = truth - q[:, i]
        info[name] = dict(
            pinball=float(np.maximum(tau * delta, (tau - 1) * delta).mean()),
            observed_cdf=float(np.mean(delta <= 0)),
        )
    return result, info


def hierarchy(history: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """M5-style score on a complete 28-day horizon. Never impute missing weights."""
    if test.duplicated(KEY + ["horizon"]).any() or set(test.horizon) != set(range(1, 29)):
        raise ValueError("requires one complete 28-day panel")
    if (test.groupby(KEY).size() != 28).any() or test.groupby(KEY).ngroups != history.groupby(
        KEY
    ).ngroups:
        raise ValueError("incomplete hierarchy")
    if history.date.max() >= test.target_date.min() or history.date.nunique() < 28:
        raise ValueError("history must precede targets")
    expected = history.date.max() + pd.to_timedelta(test.horizon, unit="D")
    if not (expected == test.target_date).all():
        raise ValueError("target dates do not match forecast horizons")
    weights = history[history.date > history.date.max() - pd.Timedelta(days=28)].copy()
    weights["revenue"] = weights.unit_sales * weights.sell_price
    valid = not (weights.sell_price.isna() & weights.unit_sales.gt(0)).any()
    totals = test.groupby("horizon")[["prediction", "target"]].sum()
    frames = []
    scores = []
    for level, keys in enumerate(LEVELS, 1):
        names = keys or ["network"]
        hist = history if keys else history.assign(network="total")
        panel = test if keys else test.assign(network="total")
        sales = weights if keys else weights.assign(network="total")
        wide = hist.groupby(names + ["date"]).unit_sales.sum().unstack().sort_index(axis=1)
        active = wide.where(wide.gt(0).cummax(axis=1))
        scale = active.T.diff().pow(2).mean()
        revenue = sales.groupby(names).revenue.sum()
        weight = revenue / revenue.sum() if revenue.sum() > 0 else revenue * np.nan
        grouped = panel.groupby(names + ["horizon"])[["prediction", "target"]].sum().reset_index()
        if not np.allclose(grouped.groupby("horizon")[["prediction", "target"]].sum(), totals):
            raise ValueError("incoherent totals")
        mse = grouped.assign(se=(grouped.prediction - grouped.target) ** 2).groupby(names).se.mean()
        if not mse.index.equals(scale.index):
            raise ValueError("hierarchy keys changed")
        rmsse = np.sqrt(mse / scale.where(scale > 0))
        defined = bool(valid and weight.notna().all() and not (weight.gt(0) & rmsse.isna()).any())
        score = float((weight * rmsse).sum()) if defined else None
        scores.append(
            dict(
                level=level,
                keys=names,
                series=len(mse),
                score=score,
                undefined=int(rmsse.isna().sum()),
            )
        )
        frames.append(grouped.assign(level=level))
    return pd.concat(frames, ignore_index=True), dict(
        levels=scores,
        wrmsse_style=float(np.mean([v["score"] for v in scores]))
        if all(v["score"] is not None for v in scores)
        else None,
        official=False,
    )
