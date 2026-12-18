"""Finite point forecasts, intermittent estimation and history-only fallbacks."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

KEY = ["item_id", "store_id"]


def constrain(values: Any) -> tuple[np.ndarray, int]:
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("predictions must be a finite vector")
    count = int((x < 0).sum())
    if count:
        logging.getLogger(__name__).info("negative_predictions_clipped=%d", count)
    return np.maximum(x, 0), count


def describe(values: np.ndarray, alpha: float = 0.1) -> dict[str, Any]:
    x = np.asarray(values, dtype=float)
    if not 0 < alpha <= 1 or not x.size or (x < 0).any() or not np.isfinite(x).all():
        raise ValueError("invalid history or smoothing parameter")
    hits = np.flatnonzero(x)
    adi = len(x) / len(hits) if len(hits) else None
    cv2 = float((x[hits].std() / x[hits].mean()) ** 2) if len(hits) else None
    kind = "inactive"
    rate = 0.0
    if adi is not None and cv2 is not None:
        kind = (
            ("smooth" if cv2 < 0.49 else "erratic")
            if adi < 1.32
            else ("intermittent" if cv2 < 0.49 else "lumpy")
        )
        size, gap = x[hits[0]], float(hits[0] + 1)
        for previous, current in zip(hits[:-1], hits[1:], strict=True):
            size += alpha * (x[current] - size)
            gap += alpha * (current - previous - gap)
        rate = float(size / gap)
    mean = float(x.mean())
    diff = np.diff(x)
    return dict(
        adi=adi,
        cv2=cv2,
        zero_fraction=1 - len(hits) / len(x),
        pattern=kind,
        volume="low" if mean < 1 else "medium" if mean < 5 else "high",
        croston=rate,
        sba=rate * (1 - alpha / 2),
        abs_scale=float(np.abs(diff).mean()) if diff.size else None,
        sq_scale=float((diff**2).mean()) if diff.size else None,
    )


def diagnostics(history: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        [
            dict(item_id=i, store_id=s, **describe(g.unit_sales.to_numpy()))
            for (i, s), g in history.sort_values("date").groupby(KEY)
        ]
    )


def fallback(history: pd.DataFrame, query: dict[str, str], origin: pd.Timestamp) -> dict[str, Any]:
    """Pool daily rates from peers with at least four weeks of observed data."""
    if history.empty:
        return dict(
            status="insufficient_data", confidence="none", support=0, policy=None, prediction=None
        )
    recent = history.loc[history.date.between(origin - pd.Timedelta(days=55), origin)]
    groups = (
        recent.groupby(KEY + ["cat_id", "dept_id"]).unit_sales.agg(["size", "mean"]).reset_index()
    )
    peers = groups[
        (groups["size"] >= 28)
        & ~((groups.item_id == query["item_id"]) & (groups.store_id == query["store_id"]))
    ]
    for keys in [
        ("item_id",),
        ("dept_id", "store_id"),
        ("cat_id", "store_id"),
        ("dept_id",),
        ("cat_id",),
        ("store_id",),
        (),
    ]:
        chosen = peers
        for k in keys:
            chosen = chosen[chosen[k] == query.get(k)]
        if len(chosen) and np.isfinite(chosen["mean"]).all() and (chosen["mean"] >= 0).all():
            return dict(
                status="pooled",
                confidence="low",
                support=len(chosen),
                policy="+".join(keys) or "global",
                prediction=float(chosen["mean"].mean()),
            )
    return dict(
        status="insufficient_data", confidence="none", support=0, policy=None, prediction=None
    )


def cold_backtest(history: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    origin = history.date.max()
    records = []
    # Freeze a deterministic cross-section. Each case withholds the entity independently.
    for _, g in list(targets.groupby(KEY))[:24]:
        q = g.iloc[0].to_dict()
        item, store = history.item_id == q["item_id"], history.store_id == q["store_id"]
        for scenario, exclude in {
            "product": item,
            "store": store,
            "pair": item & store,
            "short": item & store & (history.date <= origin - pd.Timedelta(days=7)),
        }.items():
            result = fallback(history.loc[~exclude], q, origin)
            for row in g.itertuples():
                records.append(
                    dict(
                        scenario=scenario,
                        item_id=row.item_id,
                        store_id=row.store_id,
                        horizon=row.horizon,
                        target=row.target,
                        **result,
                    )
                )
    return pd.DataFrame(records)
