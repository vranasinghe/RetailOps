"""Chronological rolling-origin folds that stop before a locked holdout."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Fold:
    """One origin. Training labels end on the origin. Validation runs after it."""

    fold_id: int
    origin: pd.Timestamp
    validation_end: pd.Timestamp


def _spaced_indices(first: int, last: int, n_folds: int) -> list[int]:
    if n_folds == 1:
        return [last]
    raw = [int(round(first + step * (last - first) / (n_folds - 1))) for step in range(n_folds)]
    if len(set(raw)) != n_folds:
        raise ValueError(
            f"cannot place {n_folds} distinct origins between positions {first} and {last}"
        )
    if raw != sorted(raw):
        raise ValueError("rolling origins are not chronological")
    return raw


def rolling_origin_folds(
    dates: list[pd.Timestamp] | pd.Series,
    *,
    n_folds: int,
    min_history_days: int,
    max_horizon: int,
    holdout_start: str | None = None,
) -> list[Fold]:
    """Place `n_folds` origins so each validation window stays inside `dates`.

    The first origin is late enough that a label at `max_horizon` already
    exists, and the last origin still has `max_horizon` days after it.
    Dates on or after `holdout_start` are excluded before placement.
    """
    if n_folds < 1:
        raise ValueError("n_folds must be positive")
    if min_history_days < 1 or max_horizon < 1:
        raise ValueError("history and horizon must be positive")
    unique = sorted({pd.Timestamp(value) for value in dates})
    if holdout_start is not None:
        cutoff = pd.Timestamp(holdout_start)
        unique = [day for day in unique if day < cutoff]
    first = min_history_days - 1 + max_horizon
    last = len(unique) - 1 - max_horizon
    if last < first:
        raise ValueError(f"need an origin at or after position {first} and at or before {last}")
    span = last - first + 1
    if span < n_folds:
        raise ValueError(f"only {span} valid origins for {n_folds} folds")
    folds: list[Fold] = []
    for fold_id, index in enumerate(_spaced_indices(first, last, n_folds)):
        origin = unique[index]
        validation_end = origin + pd.Timedelta(days=max_horizon)
        if holdout_start is not None and validation_end >= pd.Timestamp(holdout_start):
            raise ValueError("fold validation enters the locked holdout")
        if validation_end not in set(unique):
            raise ValueError("validation end is outside the supplied dates")
        folds.append(Fold(fold_id=fold_id, origin=origin, validation_end=validation_end))
    return folds
