"""Labeled synthetic overlays for the nine replay scenarios."""

from __future__ import annotations

import pandas as pd

from ml.replay.engine import ReplayEngine

SCENARIOS = (
    "stable",
    "seasonal_increase",
    "distribution_shift",
    "validation_failure",
    "performance_degradation",
    "candidate_retraining",
    "successful_promotion",
    "rejected_candidate",
    "failed_deployment",
)


def apply_overlay(history: pd.DataFrame, scenario: str) -> tuple[pd.DataFrame, str, str]:
    """Return a labeled copy. Shock is `none` when the series itself is unchanged."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown replay scenario {scenario}")
    frame = history.copy()
    overlay = f"synthetic:{scenario}"
    shock = "none"
    dates = pd.to_datetime(frame["date"])
    if scenario == "seasonal_increase":
        weekend = dates.dt.day_of_week >= 5
        sales = frame.loc[weekend, "unit_sales"].astype(float) * 1.4
        frame.loc[weekend, "unit_sales"] = sales
        shock = "weekend_sales_multiplied"
    elif scenario == "distribution_shift":
        cutoff = dates.max() - pd.Timedelta(days=14)
        shifted = dates >= cutoff
        sales = frame.loc[shifted, "unit_sales"].astype(float) + 12.0
        frame.loc[shifted, "unit_sales"] = sales
        shock = "level_shift_last_14_days"
    elif scenario == "validation_failure":
        frame.loc[frame.index[0], "unit_sales"] = -1.0
        shock = "negative_unit_sales"
    elif scenario == "performance_degradation":
        frame["prediction"] = 0.0
        shock = "predictions_set_to_zero"
    frame["synthetic_scenario"] = scenario
    frame["synthetic_overlay"] = overlay
    frame["synthetic_shock"] = shock
    return frame, overlay, shock


def start_scenario(
    history: pd.DataFrame,
    scenario: str,
    *,
    start: str,
    step: str = "daily",
) -> ReplayEngine:
    """Build an engine whose rows carry the scenario label."""
    frame, overlay, shock = apply_overlay(history, scenario)
    return ReplayEngine(
        frame,
        start=start,
        step=step,
        speed=0.0,
        scenario=scenario,
        overlay_id=overlay,
        shock=shock,
    )
