"""Direct forecasts from a loaded champion. The same feature builder as training."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION, PREDICTION_COLUMN
from ml.forecasting.features import CategoryCodes, build_at_origin, numeric_feature_columns


def generate_forecast(
    history: pd.DataFrame,
    origin: str,
    horizons: list[int],
    model: Any,
) -> list[dict[str, Any]]:
    """Score one origin. Sales after that origin are dropped before features are built."""
    origin_ts = pd.Timestamp(origin)
    visible = history.loc[pd.to_datetime(history["date"]) <= origin_ts].copy()
    if visible.empty:
        raise ValueError("no observations on or before the origin")
    codes = CategoryCodes.fit(visible)
    rows = build_at_origin(visible, origin_ts, horizons, codes)
    if rows.empty:
        raise ValueError("feature build produced no rows at the origin")
    missing = [column for column in numeric_feature_columns() if column not in rows.columns]
    if missing:
        raise ValueError("missing features: " + ",".join(missing))
    cast = {column: "float64" for column in numeric_feature_columns()}
    predicted = model.predict(rows.astype(cast))
    frame = predicted if isinstance(predicted, pd.DataFrame) else pd.DataFrame(predicted)
    if PREDICTION_COLUMN not in frame.columns:
        raise ValueError("model output has no prediction column")
    values = frame[PREDICTION_COLUMN].tolist()
    if len(values) != len(rows):
        raise ValueError("prediction count does not match feature rows")
    output: list[dict[str, Any]] = []
    for index, row in rows.reset_index(drop=True).iterrows():
        output.append(
            {
                "item_id": str(row["item_id"]),
                "store_id": str(row["store_id"]),
                "origin_date": origin_ts.date().isoformat(),
                "target_date": pd.Timestamp(row["target_date"]).date().isoformat(),
                "horizon": int(row["horizon"]),
                "prediction": float(values[int(index)]),
                "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
            }
        )
    return output
