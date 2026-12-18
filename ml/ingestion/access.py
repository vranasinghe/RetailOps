"""Data access contract for Phase 03.

Four separate entry points, one per kind of data:

- `load_development`: observations before the locked holdout. Training, tuning,
  feature selection, and preprocessing fits read only this.
- `ml.forecasting.holdout.load_locked_holdout`: the final 28 observed days. It is a
  separate function so that a call to it is explicit and easy to search for.
- `load_future_calendar`: calendar rows after the last observed sales day. They
  carry known calendar features and no sales.
- `load_dataset_metadata`: provenance, selection, and artifact checksums.

These are logical boundaries in one process. The holdout file sits on the same
disk with the same permissions; nothing at the operating-system level stops a
caller from opening it directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from ml.ingestion.catalog import IngestionReport
from ml.ingestion.paths import sha256_file


class IncompleteArtifactsError(RuntimeError):
    """A published artifact is missing or its bytes differ from the recorded checksum."""


def verify_artifacts(
    data_root: Path, report: IngestionReport, *, only: list[str | None] | None = None
) -> None:
    """Check recorded artifact checksums. Reports from before phase02.2 have none."""
    wanted = None if only is None else {name for name in only if name}
    for relative, expected in sorted(report.artifact_checksums.items()):
        if wanted is not None and relative not in wanted:
            continue
        path = data_root / relative
        if not path.is_file():
            raise IncompleteArtifactsError(
                f"dataset {report.dataset_version} is missing {Path(relative).name}"
            )
        if sha256_file(path) != expected:
            raise IncompleteArtifactsError(
                f"dataset {report.dataset_version} has a changed {Path(relative).name}"
            )


def load_development(data_root: Path, report: IngestionReport) -> pd.DataFrame:
    """Pre-holdout observations. The holdout file is never opened."""
    from ml.training_gate import load_training_frame

    return load_training_frame(data_root, report)


def load_future_calendar(data_root: Path, report: IngestionReport) -> pd.DataFrame:
    """Calendar rows after the last observed day. There is no `unit_sales` column."""
    if report.parquet_future_calendar is None:
        return pd.DataFrame()
    verify_artifacts(data_root, report, only=[report.parquet_future_calendar])
    return pd.read_parquet(data_root / report.parquet_future_calendar)


def load_dataset_metadata(data_root: Path, report: IngestionReport) -> dict[str, Any]:
    if report.metadata_path is None:
        raise IncompleteArtifactsError(f"dataset {report.dataset_version} has no metadata file")
    path = data_root / report.metadata_path
    if not path.is_file():
        raise IncompleteArtifactsError(f"dataset {report.dataset_version} is missing metadata.json")
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload
