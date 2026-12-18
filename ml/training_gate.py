"""Training and replay reads. Locked holdout files are not opened here."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.ingestion.access import verify_artifacts
from ml.ingestion.catalog import IngestionReport
from ml.ingestion.quality import TRAINABLE_OUTCOMES


class TrainingRefused(RuntimeError):
    """The dataset version is not allowed to feed training or replay."""


def require_training_allowed(report: IngestionReport) -> None:
    """Refuse FAIL and QUARANTINED versions."""
    if report.outcome not in TRAINABLE_OUTCOMES or not report.training_allowed:
        raise TrainingRefused(report.outcome)


def _trainable_path(data_root: Path, report: IngestionReport) -> Path:
    if report.parquet_trainable is None:
        raise TrainingRefused(report.outcome)
    return data_root / report.parquet_trainable


def load_training_frame(data_root: Path, report: IngestionReport) -> pd.DataFrame:
    """Load pre-holdout observations. Does not open the locked holdout file."""
    require_training_allowed(report)
    path = _trainable_path(data_root, report)
    verify_artifacts(data_root, report, only=[report.parquet_trainable])
    frame = pd.read_parquet(path)
    if report.holdout_start is not None:
        holdout_start = pd.Timestamp(report.holdout_start)
        if pd.to_datetime(frame["date"]).max() >= holdout_start:
            raise TrainingRefused("training frame contains locked holdout dates")
    return frame


def load_replay_frame(data_root: Path, report: IngestionReport, as_of: str) -> pd.DataFrame:
    """Observations on or before `as_of`. The as-of date must stay before the holdout."""
    frame = load_training_frame(data_root, report)
    as_of_timestamp = pd.Timestamp(as_of)
    if report.holdout_start is not None and as_of_timestamp >= pd.Timestamp(report.holdout_start):
        raise TrainingRefused("replay as_of enters the locked holdout")
    visible = frame.loc[pd.to_datetime(frame["date"]) <= as_of_timestamp].copy()
    return visible
