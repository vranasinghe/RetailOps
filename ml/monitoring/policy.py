"""Configurable monitoring windows, thresholds, and retraining cooldown."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class MonitoringPolicy:
    """Seasonal windows and the thresholds a report stores."""

    reference_days: int
    current_days: int
    align_weekdays: bool
    drift_share: float
    drift_threshold: float
    numeric_method: str
    wape_threshold: float
    consecutive_windows: int
    cooldown_hours: int
    min_new_rows: int


def load_policy(path: Path) -> MonitoringPolicy:
    """Read the YAML policy. Missing keys raise."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("monitoring policy must be a mapping")
    return MonitoringPolicy(
        reference_days=int(raw["reference_days"]),
        current_days=int(raw["current_days"]),
        align_weekdays=bool(raw["align_weekdays"]),
        drift_share=float(raw["drift_share"]),
        drift_threshold=float(raw["drift_threshold"]),
        numeric_method=str(raw["numeric_method"]),
        wape_threshold=float(raw["wape_threshold"]),
        consecutive_windows=int(raw["consecutive_windows"]),
        cooldown_hours=int(raw["cooldown_hours"]),
        min_new_rows=int(raw["min_new_rows"]),
    )
