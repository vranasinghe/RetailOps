"""Direct rows and rolling-origin folds shared by validation and tuning."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ml.forecasting.features import CategoryCodes, build_direct_rows
from ml.forecasting.splits import Fold, rolling_origin_folds


@dataclass(frozen=True)
class Backtest:
    """Observed history, its direct rows, and the folds placed on it."""

    observed: pd.DataFrame
    rows: pd.DataFrame
    folds: list[Fold]


def prepare_backtest(
    history: pd.DataFrame,
    *,
    horizons: list[int],
    n_folds: int,
    min_history_days: int,
    holdout_start: str | None,
) -> Backtest:
    """Build rows once. Refuses history that reaches the locked holdout."""
    observed = history.copy()
    observed["date"] = pd.to_datetime(observed["date"])
    if holdout_start is not None and observed["date"].max() >= pd.Timestamp(holdout_start):
        raise ValueError("backtest received locked holdout dates")
    codes = CategoryCodes.fit(observed)
    folds = rolling_origin_folds(
        observed["date"],
        n_folds=n_folds,
        min_history_days=min_history_days,
        max_horizon=max(horizons),
        holdout_start=holdout_start,
    )
    rows = build_direct_rows(
        observed,
        horizons=horizons,
        calendar=observed,
        codes=codes,
        sales_for_targets=observed,
    )
    rows["origin_date"] = pd.to_datetime(rows["origin_date"])
    rows["target_date"] = pd.to_datetime(rows["target_date"])
    return Backtest(observed=observed, rows=rows, folds=folds)


def fold_frames(backtest: Backtest, fold: Fold) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Training rows whose label is known at the origin, and the origin's validation rows."""
    rows = backtest.rows
    train = rows.loc[rows["target_date"] <= fold.origin]
    valid = rows.loc[rows["origin_date"] == fold.origin]
    if train.empty or valid.empty:
        raise ValueError(f"fold {fold.fold_id} has no training or validation rows")
    if pd.to_datetime(valid["target_date"]).max() != fold.validation_end:
        raise ValueError(f"fold {fold.fold_id} validation dates do not match the splitter")
    return train, valid
