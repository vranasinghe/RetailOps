"""Reference and current windows. Equal-length blocks keep the weekday mix."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ml.monitoring.policy import MonitoringPolicy


@dataclass(frozen=True)
class WindowSlice:
    start: str
    end: str
    rows: pd.DataFrame
    weekday_counts: dict[str, int]


@dataclass(frozen=True)
class WindowPair:
    reference: WindowSlice
    current: WindowSlice
    weekday_alignment: str


def _slice(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> WindowSlice:
    dates = pd.to_datetime(frame["date"])
    rows = frame.loc[(dates >= start) & (dates <= end)].copy()
    counts = pd.to_datetime(rows["date"]).dt.day_name().value_counts().sort_index()
    return WindowSlice(
        start=start.date().isoformat(),
        end=end.date().isoformat(),
        rows=rows,
        weekday_counts={str(name): int(value) for name, value in counts.items()},
    )


def select_windows(frame: pd.DataFrame, as_of: str, policy: MonitoringPolicy) -> WindowPair:
    """Take the current block ending at `as_of` and the previous block of the same length."""
    dates = pd.to_datetime(frame["date"])
    if dates.empty:
        raise ValueError("monitoring frame has no dates")
    current_end = min(pd.Timestamp(as_of), dates.max())
    current_start = current_end - pd.Timedelta(days=policy.current_days - 1)
    reference_end = current_start - pd.Timedelta(days=1)
    reference_start = reference_end - pd.Timedelta(days=policy.reference_days - 1)
    current = _slice(frame, current_start, current_end)
    reference = _slice(frame, reference_start, reference_end)
    if policy.align_weekdays and current.weekday_counts == reference.weekday_counts:
        alignment = "same_weekday_counts"
    elif policy.align_weekdays:
        alignment = "weekday_mix_differs_descriptive"
    else:
        alignment = "not_aligned"
    return WindowPair(reference=reference, current=current, weekday_alignment=alignment)
