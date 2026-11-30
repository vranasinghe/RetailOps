"""Checks that origin features ignore sales after the origin."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

FeatureBuilder = Callable[[pd.DataFrame], pd.DataFrame]


class LeakageError(RuntimeError):
    """A feature changed when only post-origin sales changed."""


def assert_features_ignore_future_sales(
    builder: FeatureBuilder,
    panel: pd.DataFrame,
    origin: pd.Timestamp,
    feature_columns: list[str],
) -> None:
    """Raise when mutating unit sales after `origin` changes `feature_columns`."""
    mutated = panel.copy()
    future = pd.to_datetime(mutated["date"]) > pd.Timestamp(origin)
    mutated.loc[future, "unit_sales"] = mutated.loc[future, "unit_sales"].astype(float) + 1000.0
    original = builder(panel).reset_index(drop=True)
    changed = builder(mutated).reset_index(drop=True)
    left = original.loc[:, feature_columns]
    right = changed.loc[:, feature_columns]
    if not left.equals(right):
        raise LeakageError("feature values changed when sales after the origin changed")
