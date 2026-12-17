"""Pyfunc wrapper for every forecast family."""

from __future__ import annotations

import os
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow.pyfunc
import numpy as np
import pandas as pd

from ml.forecasting.baselines import (
    moving_average_predict,
    seasonal_naive_predict,
    tsb_predict,
    weekday_mean_predict,
)
from ml.forecasting.contract import PREDICTION_COLUMN
from ml.forecasting.phase12.demand import constrain

IDENTITY = ("item_id", "store_id", "origin_date", "target_date")


class DemandForecaster(mlflow.pyfunc.PythonModel):  # type: ignore[misc, name-defined]
    """Serve one logged family. Boosters and history are artifact files, not uploads."""

    def __init__(
        self,
        model_type: str,
        feature_columns: list[str],
        feature_pipeline_version: str,
        seasonal_period: int = 7,
    ) -> None:
        self.model_type = model_type
        self.feature_columns = list(feature_columns)
        self.feature_pipeline_version = feature_pipeline_version
        self.seasonal_period = seasonal_period
        self._booster: Any = None
        self._history: pd.DataFrame | None = None

    def load_context(self, context: Any) -> None:
        if self.model_type == "lightgbm":
            import lightgbm as lgb

            self._booster = lgb.Booster(model_file=context.artifacts["booster"])
        elif self.model_type == "xgboost":
            import xgboost as xgb

            booster = xgb.Booster()
            booster.load_model(context.artifacts["booster"])
            self._booster = booster
        elif "history" in context.artifacts:
            self._history = pd.read_parquet(context.artifacts["history"])

    def predict(self, context: Any, model_input: Any, params: Any | None = None) -> pd.DataFrame:
        del context, params
        frame = pd.DataFrame(model_input).copy()
        missing = [column for column in self.feature_columns if column not in frame.columns]
        if missing:
            raise ValueError("missing features: " + ",".join(missing))
        values = self._values(frame)
        return pd.DataFrame(
            {PREDICTION_COLUMN: constrain(np.asarray(values, dtype=float).reshape(-1))[0]}
        )

    def _values(self, frame: pd.DataFrame) -> Any:
        if self.model_type == "naive":
            return frame["lag_1"].to_numpy(dtype=float)
        if self.model_type == "seasonal_naive":
            if self._history is not None and set(IDENTITY).issubset(frame.columns):
                return seasonal_naive_predict(frame, self._history, self.seasonal_period)
            return frame["lag_1"].to_numpy(dtype=float)
        if self.model_type == "moving_average":
            return moving_average_predict(frame)
        if self.model_type in {"weekday_mean", "tsb"}:
            if self._history is None:
                raise ValueError(f"{self.model_type} needs the logged history")
            if not set(IDENTITY).issubset(frame.columns):
                # A health check without row identity cannot name a series. NaN, not a guess.
                return np.full(len(frame), np.nan, dtype=float)
            if self.model_type == "weekday_mean":
                return weekday_mean_predict(frame, self._history)
            return tsb_predict(frame, self._history)
        if self.model_type == "lightgbm":
            if self._booster is None:
                raise ValueError("lightgbm booster is not loaded")
            return self._booster.predict(frame.loc[:, self.feature_columns].astype(float))
        if self.model_type == "xgboost":
            if self._booster is None:
                raise ValueError("xgboost booster is not loaded")
            import xgboost as xgb

            matrix = xgb.DMatrix(frame.loc[:, self.feature_columns].astype(float))
            return self._booster.predict(matrix)
        raise ValueError(f"unknown model type {self.model_type}")
