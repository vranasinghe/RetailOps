"""Ingestion pipeline. Raw files are read and never rewritten."""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ml.ingestion.catalog import DatasetCatalog, IngestionReport
from ml.ingestion.paths import resolve_inside_root, sha256_file
from ml.ingestion.profiles import ProfileSelectionError, profile_stores, select_sales
from ml.ingestion.quality import (
    QUARANTINED,
    TRAINABLE_OUTCOMES,
    QualityAssessment,
    assess_quality,
)
from ml.ingestion.transform import REQUIRED_SALES_COLUMNS, transform_sales
from ml.ingestion.version import CODE_VERSION


@dataclass(frozen=True)
class IngestConfig:
    """Thresholds. Changing them changes the idempotency key."""

    holdout_days: int = 28
    quarantine_series_fraction: float = 0.05
    extreme_sales: int = 1000
    zero_fraction_warning: float = 0.9


@dataclass(frozen=True)
class IngestRequest:
    """One ingestion call."""

    data_root: Path
    profile: str
    sales: Path
    calendar: Path
    prices: Path
    source: str
    license_note: str
    config: IngestConfig = IngestConfig()


READ_CHUNK_ROWS = 200_000
SERIES_KEY = ["store_id", "item_id"]


def read_sales(path: Path, profile: str) -> pd.DataFrame:
    """Read the wide sales file, keeping only the profile's stores.

    The M5 evaluation file holds 30,490 series by 1,941 days, so a profile that
    names its stores never holds the other stores in memory.
    """
    stores = profile_stores(profile)
    header = pd.read_csv(path, nrows=0)
    if stores is None or "store_id" not in header.columns:
        return pd.read_csv(path)
    parts = [
        chunk.loc[chunk["store_id"].isin(stores)]
        for chunk in pd.read_csv(path, chunksize=READ_CHUNK_ROWS)
    ]
    if not parts:
        return header
    return pd.concat(parts, ignore_index=True)


def _series_keys(sales: pd.DataFrame, profile: str) -> set[str] | None:
    if any(column not in sales.columns for column in REQUIRED_SALES_COLUMNS):
        return None
    selected = select_sales(sales, profile)
    return set(_joined_key(selected))


def _joined_key(frame: pd.DataFrame) -> pd.Series:
    return frame["store_id"].astype(str) + "\x1f" + frame["item_id"].astype(str)


def read_prices(path: Path, keys: set[str] | None) -> pd.DataFrame:
    """Read weekly prices for the selected series only.

    Duplicate price keys are still found, because every row of a selected series is kept.
    """
    header = pd.read_csv(path, nrows=0)
    if keys is None or any(column not in header.columns for column in SERIES_KEY):
        return pd.read_csv(path)
    parts = [
        chunk.loc[_joined_key(chunk).isin(keys)]
        for chunk in pd.read_csv(path, chunksize=READ_CHUNK_ROWS)
    ]
    if not parts:
        return header
    return pd.concat(parts, ignore_index=True)


def _idempotency_key(profile: str, checksums: dict[str, str], config: IngestConfig) -> str:
    payload = {
        "profile": profile,
        "code_version": CODE_VERSION,
        "checksums": checksums,
        "holdout_days": config.holdout_days,
        "quarantine_series_fraction": config.quarantine_series_fraction,
        "extreme_sales": config.extreme_sales,
        "zero_fraction_warning": config.zero_fraction_warning,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _split_holdout(
    frame: pd.DataFrame, holdout_days: int
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    dates = sorted(pd.to_datetime(frame["date"].unique()))
    if len(dates) <= holdout_days:
        raise ValueError("insufficient_history")
    holdout_start = pd.Timestamp(dates[-holdout_days])
    trainable = frame.loc[pd.to_datetime(frame["date"]) < holdout_start].copy()
    locked = frame.loc[pd.to_datetime(frame["date"]) >= holdout_start].copy()
    return trainable, locked, holdout_start.date().isoformat()


def _sweep(processed: Path, known: set[str]) -> None:
    if not processed.exists():
        return
    for child in processed.iterdir():
        if child.is_dir() and child.name not in known:
            shutil.rmtree(child)


def _relative(data_root: Path, path: Path) -> str:
    return path.resolve().relative_to(data_root.resolve()).as_posix()


def _write_parquet(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)


def ingest(request: IngestRequest) -> IngestionReport:
    """Ingest one profile. A repeated call with the same bytes returns the same version."""
    started = time.perf_counter()
    data_root = request.data_root.resolve()
    sales_path = resolve_inside_root(data_root, request.sales)
    calendar_path = resolve_inside_root(data_root, request.calendar)
    prices_path = resolve_inside_root(data_root, request.prices)
    checksums = {
        "sales": sha256_file(sales_path),
        "calendar": sha256_file(calendar_path),
        "prices": sha256_file(prices_path),
    }
    checksums_before = dict(checksums)
    key = _idempotency_key(request.profile, checksums, request.config)
    version_id = key[:16]
    catalog = DatasetCatalog(data_root / "catalog" / "datasets.sqlite")
    try:
        _sweep(data_root / "processed", catalog.version_ids())
        existing = catalog.get_by_key(key)
        if existing is not None:
            return existing

        try:
            sales = read_sales(sales_path, request.profile)
            calendar = pd.read_csv(calendar_path)
            prices = read_prices(prices_path, _series_keys(sales, request.profile))
            transformed = transform_sales(sales, calendar, prices, request.profile)
        except ProfileSelectionError:
            raise
        assessment = assess_quality(
            transformed.frame,
            transformed.reasons,
            quarantine_series_fraction=request.config.quarantine_series_fraction,
            extreme_sales=request.config.extreme_sales,
            zero_fraction_warning=request.config.zero_fraction_warning,
        )
        report = _assemble_report(
            request=request,
            version_id=version_id,
            key=key,
            checksums=checksums,
            transformed_frame=transformed.frame,
            assessment=assessment,
            unmapped_day_count=transformed.unmapped_day_count,
            join_row_delta=transformed.join_row_delta,
            started=started,
        )
        trainable_path: Path | None = None
        holdout_path: Path | None = None
        if assessment.outcome in TRAINABLE_OUTCOMES and not transformed.frame.empty:
            try:
                trainable, locked, holdout_start = _split_holdout(
                    transformed.frame, request.config.holdout_days
                )
            except ValueError:
                assessment.outcome = "FAIL"
                assessment.reasons.append("insufficient_history")
                report = _assemble_report(
                    request=request,
                    version_id=version_id,
                    key=key,
                    checksums=checksums,
                    transformed_frame=transformed.frame,
                    assessment=assessment,
                    unmapped_day_count=transformed.unmapped_day_count,
                    join_row_delta=transformed.join_row_delta,
                    started=started,
                )
            else:
                out_dir = data_root / "processed" / version_id
                trainable_path = out_dir / "trainable.parquet"
                holdout_path = out_dir / "locked_holdout.parquet"
                try:
                    _write_parquet(trainable_path, trainable)
                    _write_parquet(holdout_path, locked)
                    report = _assemble_report(
                        request=request,
                        version_id=version_id,
                        key=key,
                        checksums=checksums,
                        transformed_frame=transformed.frame,
                        assessment=assessment,
                        unmapped_day_count=transformed.unmapped_day_count,
                        join_row_delta=transformed.join_row_delta,
                        started=started,
                        holdout_start=holdout_start,
                        training_row_count=int(len(trainable)),
                        locked_row_count=int(len(locked)),
                        parquet_trainable=_relative(data_root, trainable_path),
                        parquet_holdout=_relative(data_root, holdout_path),
                    )
                except Exception:
                    if out_dir.exists():
                        shutil.rmtree(out_dir)
                    raise
        catalog.insert(report)
        checksums_after = {
            "sales": sha256_file(sales_path),
            "calendar": sha256_file(calendar_path),
            "prices": sha256_file(prices_path),
        }
        if checksums_after != checksums_before:
            raise RuntimeError("raw dataset bytes changed during ingestion")
        return report
    finally:
        catalog.close()


def _assemble_report(
    *,
    request: IngestRequest,
    version_id: str,
    key: str,
    checksums: dict[str, str],
    transformed_frame: pd.DataFrame,
    assessment: QualityAssessment,
    unmapped_day_count: int,
    join_row_delta: int,
    started: float,
    holdout_start: str | None = None,
    training_row_count: int = 0,
    locked_row_count: int = 0,
    parquet_trainable: str | None = None,
    parquet_holdout: str | None = None,
) -> IngestionReport:
    frame = transformed_frame
    date_min = None
    date_max = None
    series_count = 0
    item_count = 0
    store_count = 0
    if not frame.empty and "date" in frame.columns and frame["date"].notna().any():
        dates = pd.to_datetime(frame["date"])
        date_min = pd.Timestamp(dates.min()).date().isoformat()
        date_max = pd.Timestamp(dates.max()).date().isoformat()
    if not frame.empty and {"item_id", "store_id"}.issubset(frame.columns):
        series_count = int(frame.groupby(["item_id", "store_id"], sort=False).ngroups)
        item_count = int(frame["item_id"].nunique())
        store_count = int(frame["store_id"].nunique())
    outcome = assessment.outcome
    if outcome == QUARANTINED:
        training_allowed = False
    else:
        training_allowed = outcome in TRAINABLE_OUTCOMES and parquet_trainable is not None
    return IngestionReport(
        dataset_version=version_id,
        idempotency_key=key,
        outcome=outcome,
        profile=request.profile,
        source=request.source,
        license_note=request.license_note,
        code_version=CODE_VERSION,
        file_checksums=checksums,
        reasons=list(assessment.reasons),
        warnings=list(assessment.warnings),
        row_count=int(len(frame)),
        series_count=series_count,
        item_count=item_count,
        store_count=store_count,
        null_counts=assessment.null_counts,
        duplicate_key_count=assessment.duplicate_key_count,
        negative_sales_count=assessment.negative_sales_count,
        negative_price_count=assessment.negative_price_count,
        unmapped_day_count=unmapped_day_count,
        join_row_delta=join_row_delta,
        missing_price_count=assessment.missing_price_count,
        zero_sales_count=assessment.zero_sales_count,
        gap_series_count=assessment.gap_series_count,
        date_min=date_min,
        date_max=date_max,
        holdout_start=holdout_start,
        training_row_count=training_row_count,
        locked_row_count=locked_row_count,
        duration_seconds=round(time.perf_counter() - started, 6),
        training_allowed=training_allowed,
        parquet_trainable=parquet_trainable,
        parquet_holdout=parquet_holdout,
    )
