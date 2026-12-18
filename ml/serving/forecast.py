"""Direct forecasts from a loaded champion. The same feature builder as training."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION, PREDICTION_COLUMN
from ml.forecasting.features import CategoryCodes, build_at_origin, numeric_feature_columns
from ml.forecasting.phase12.demand import constrain
from ml.monitoring.metrics import CORRECTED, MISSING


def generate_forecast(
    history: pd.DataFrame,
    origin: str,
    horizons: list[int],
    model: Any,
    *,
    codes: CategoryCodes | None = None,
) -> list[dict[str, Any]]:
    """Score one origin with the same rows training builds.

    `build_at_origin` drops sales after the origin itself. The full frame is passed
    so target-date calendar fields (events, SNAP) are known in advance, as in training.
    Only visible identifiers enter category encoding.
    """
    return score_forecast(prepare_forecast(history, origin, horizons, codes=codes), model)


def prepare_forecast(
    history: pd.DataFrame,
    origin: str,
    horizons: list[int],
    *,
    codes: CategoryCodes | None = None,
) -> pd.DataFrame:
    """Build the immutable model input for a versioned series request."""
    origin_ts = pd.Timestamp(origin)
    if not (pd.to_datetime(history["date"]) <= origin_ts).any():
        raise ValueError("no observations on or before the origin")
    codes = codes or CategoryCodes.fit(history.loc[pd.to_datetime(history["date"]) <= origin_ts])
    rows = build_at_origin(history, origin_ts, horizons, codes)
    if rows.empty:
        raise ValueError("feature build produced no rows at the origin")
    missing = [column for column in numeric_feature_columns() if column not in rows.columns]
    if missing:
        MISSING.inc(len(missing))
        raise ValueError("missing features: " + ",".join(missing))
    cast = {column: "float64" for column in numeric_feature_columns()}
    scored = rows.astype(cast)
    # Row identity passes through the model signature for the history-based baselines.
    scored["item_id"] = scored["item_id"].astype(str)
    scored["store_id"] = scored["store_id"].astype(str)
    scored["origin_date"] = pd.to_datetime(scored["origin_date"])
    scored["target_date"] = pd.to_datetime(scored["target_date"])
    return scored


def score_forecast(rows: pd.DataFrame, model: Any) -> list[dict[str, Any]]:
    """Keep model-side mutations out of the feature cache."""
    predicted = model.predict(rows.copy(deep=True))
    frame = predicted if isinstance(predicted, pd.DataFrame) else pd.DataFrame(predicted)
    if PREDICTION_COLUMN not in frame.columns:
        raise ValueError("model output has no prediction column")
    values, corrected = constrain(frame[PREDICTION_COLUMN].to_numpy())
    CORRECTED.inc(corrected)
    if len(values) != len(rows):
        raise ValueError("prediction count does not match feature rows")
    output: list[dict[str, Any]] = []
    for index, row in rows.reset_index(drop=True).iterrows():
        output.append(
            {
                "item_id": str(row["item_id"]),
                "store_id": str(row["store_id"]),
                "origin_date": pd.Timestamp(row["origin_date"]).date().isoformat(),
                "target_date": pd.Timestamp(row["target_date"]).date().isoformat(),
                "horizon": int(row["horizon"]),
                "prediction": float(values[int(index)]),
                "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
            }
        )
    return output
