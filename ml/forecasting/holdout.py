"""Locked-holdout reads. Selection code does not import this module."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.ingestion.catalog import IngestionReport
from ml.training_gate import TrainingRefused


def load_locked_holdout(data_root: Path, report: IngestionReport) -> pd.DataFrame:
    """Open the holdout parquet. Call this only after the candidate is chosen."""
    if report.parquet_holdout is None or report.holdout_start is None:
        raise TrainingRefused("locked holdout is unavailable")
    frame = pd.read_parquet(data_root / report.parquet_holdout)
    if pd.to_datetime(frame["date"]).min() < pd.Timestamp(report.holdout_start):
        raise TrainingRefused("holdout file contains pre-holdout dates")
    return frame
