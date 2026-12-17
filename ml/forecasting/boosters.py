"""CPU tree models. Callers pass the tree budget; this module does not enlarge it."""

from __future__ import annotations

from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb

from ml.forecasting.phase12.demand import constrain


def fit_lightgbm(features: pd.DataFrame, target: np.ndarray, params: dict[str, Any]) -> Any:
    model = lgb.LGBMRegressor(**params)
    model.fit(features.astype(float), target)
    return model


def fit_xgboost(features: pd.DataFrame, target: np.ndarray, params: dict[str, Any]) -> Any:
    model = xgb.XGBRegressor(**params)
    model.fit(features.astype(float), target)
    return model


def predict_booster(model: Any, features: pd.DataFrame) -> np.ndarray:
    return constrain(model.predict(features.astype(float)))[0]
