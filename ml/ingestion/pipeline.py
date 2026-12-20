"""Ingestion pipeline. Raw files are read and never rewritten.

One call moves through these run states (table `ingestion_runs`):

    PROCESSING -> VALIDATING -> PUBLISHING -> READY
    REUSED    identical inputs already have a dataset version
    REJECTED  the quality outcome is FAIL or QUARANTINED; the report is stored, no files
    FAILED    an exception stopped the run; nothing was published

Files are written under `<data_root>/staging/<run_id>/`, checked, and moved into
`processed/` in one directory rename while the publish lock is held. The catalog
row is inserted under the same lock; if the insert fails the moved directory is
removed again. A crash between the rename and the insert leaves a directory with no
catalog row, which the next publish removes. Rename and insert are two steps, not
one transaction; the lock and the sweep are what keep them consistent.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from ml.ingestion.access import verify_artifacts
from ml.ingestion.catalog import DatasetCatalog, IngestionReport
from ml.ingestion.locks import claim_staging, cleanup_staging, file_lock
from ml.ingestion.paths import resolve_inside_root, sha256_file
from ml.ingestion.profiles import profile_definition, select_sales
from ml.ingestion.quality import (
    PASS,
    PASS_WITH_WARNINGS,
    QUARANTINED,
    TRAINABLE_OUTCOMES,
    QualityAssessment,
    assess_quality,
)
from ml.ingestion.transform import (
    REQUIRED_CALENDAR_COLUMNS,
    TransformResult,
    transform_sales,
)
from ml.ingestion.version import CODE_VERSION

logger = logging.getLogger("retailops.ingestion")

__all__ = ["TransformResult", "transform_sales"]


class IngestConfigError(ValueError):
    """A configuration value is out of range."""


class SourceChangedError(RuntimeError):
    """A source file changed while it was being ingested. Nothing was published."""


@dataclass(frozen=True)
class IngestConfig:
    """Thresholds and read sizes.

    Thresholds are part of the idempotency key. Chunk sizes are not: they change
    memory use and never the result.
    """

    holdout_days: int = 28
    quarantine_series_fraction: float = 0.05
    extreme_sales: int = 1000
    zero_fraction_warning: float = 0.9
    sales_chunk_rows: int = 1_000
    price_chunk_rows: int = 500_000

    def __post_init__(self) -> None:
        for name in ("sales_chunk_rows", "price_chunk_rows", "holdout_days"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise IngestConfigError(f"{name} must be a positive integer, got {value!r}")


@dataclass(frozen=True)
class IngestRequest:
    """One ingestion call.

    `source_root` is the directory the three source files must resolve inside. It
    defaults to `data_root`. Outputs always go under `data_root`.
    """

    data_root: Path
    profile: str
    sales: Path
    calendar: Path
    prices: Path
    source: str
    license_note: str
    config: IngestConfig = IngestConfig()
    source_root: Path | None = None
    provenance: dict[str, Any] | None = None


@dataclass
class ReadResult:
    """Rows kept from a streamed read, and how many rows were looked at."""

    frame: pd.DataFrame
    rows_scanned: int
    rows_retained: int


SERIES_KEY = ["store_id", "item_id"]
SeriesKeys = set[tuple[str, str]]


def _keys_of(frame: pd.DataFrame) -> pd.Index:
    return pd.MultiIndex.from_arrays([frame["store_id"].astype(str), frame["item_id"].astype(str)])


def _filtered_read(
    path: Path,
    keys: SeriesKeys | None,
    chunk_rows: int,
    *,
    keep_rows: set[int] | None = None,
    total_rows: int | None = None,
) -> ReadResult:
    """Stream `path` in chunks and keep rows whose (store, item) pair is in `keys`.

    `keep_rows` (0-based data-row positions, from a previous scan) lets the parser
    skip every other row before converting it. The key filter still runs after.
    """
    header = pd.read_csv(path, nrows=0)
    filterable = keys is not None and all(column in header.columns for column in SERIES_KEY)
    parts: list[pd.DataFrame] = []
    scanned = 0
    skip: set[int] | None = None
    if keep_rows is not None and total_rows is not None:
        skip = {row + 1 for row in range(total_rows) if row not in keep_rows}
    for chunk in pd.read_csv(path, chunksize=chunk_rows, skiprows=skip):
        scanned += len(chunk)
        if filterable:
            assert keys is not None
            chunk = chunk.loc[_keys_of(chunk).isin(keys)]
        if not chunk.empty:
            parts.append(chunk)
    frame = pd.concat(parts, ignore_index=True) if parts else header
    if total_rows is not None:
        scanned = total_rows
    return ReadResult(frame=frame, rows_scanned=scanned, rows_retained=len(frame))


def scan_series(path: Path, chunk_rows: int) -> ReadResult:
    """Read only the id columns of the wide sales file, every row, in chunks."""
    header = pd.read_csv(path, nrows=0)
    wanted = [
        column
        for column in ("item_id", "dept_id", "cat_id", "store_id", "state_id")
        if column in header.columns
    ]
    parts = [chunk for chunk in pd.read_csv(path, usecols=wanted, chunksize=chunk_rows)]
    frame = pd.concat(parts, ignore_index=True) if parts else header.loc[:, wanted]
    return ReadResult(frame=frame, rows_scanned=len(frame), rows_retained=len(frame))


def read_sales(
    path: Path,
    keys: SeriesKeys | None,
    chunk_rows: int,
    *,
    positions: set[int] | None = None,
    total_rows: int | None = None,
) -> ReadResult:
    """Read the wide sales file in chunks, keeping only the selected (store, item) pairs.

    The other series are dropped chunk by chunk, before any wide-to-long conversion,
    so peak memory is one chunk plus the selected rows. With `positions` from
    `scan_series`, unselected rows are skipped by the parser and never converted.
    """
    return _filtered_read(path, keys, chunk_rows, keep_rows=positions, total_rows=total_rows)


def read_prices(path: Path, keys: SeriesKeys | None, chunk_rows: int) -> ReadResult:
    """Read weekly prices for the selected (store, item) pairs only.

    The filter is on the pair, not on store and item separately. Every price row of
    a selected pair is kept, so duplicate keys are still found across chunks.
    """
    return _filtered_read(path, keys, chunk_rows)


def _idempotency_key(profile: str, checksums: dict[str, str], config: IngestConfig) -> str:
    payload = {
        "profile": profile,
        "profile_definition": profile_definition(profile),
        "code_version": CODE_VERSION,
        "checksums": checksums,
        "holdout_days": config.holdout_days,
        "quarantine_series_fraction": config.quarantine_series_fraction,
        "extreme_sales": config.extreme_sales,
        "zero_fraction_warning": config.zero_fraction_warning,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _holdout_start(frame: pd.DataFrame, holdout_days: int) -> pd.Timestamp | None:
    if frame.empty or "date" not in frame.columns:
        return None
    dates = sorted(pd.to_datetime(frame["date"].unique()))
    if len(dates) <= holdout_days:
        return None
    return pd.Timestamp(dates[-holdout_days])


def _sweep(processed: Path, known: set[str]) -> None:
    """Remove published directories that have no catalog row (an interrupted publish)."""
    if not processed.exists():
        return
    for child in processed.iterdir():
        if child.is_dir() and not child.is_symlink() and child.name not in known:
            shutil.rmtree(child)


def _write_parquet(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)


def _describe_source(role: str, path: Path) -> dict[str, Any]:
    return {
        "role": role,
        "file_name": path.name,
        "size_bytes": path.stat().st_size,
        "algorithm": "sha256",
        "checksum": sha256_file(path),
    }


def _log(event: str, **fields: object) -> None:
    logger.info("event=%s %s", event, " ".join(f"{key}={value}" for key, value in fields.items()))


def _series_digest(selected: pd.DataFrame) -> str:
    lines = sorted(
        f"{store}\x1f{item}"
        for store, item in zip(selected["store_id"], selected["item_id"], strict=True)
    )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _selection(profile: str, selected: pd.DataFrame | None) -> dict[str, Any]:
    summary: dict[str, Any] = {"profile": profile, "definition": profile_definition(profile)}
    if selected is None:
        summary.update(series_count=0, store_ids=[], item_count=0, series_sha256=None)
        return summary
    summary.update(
        series_count=int(len(selected)),
        store_ids=sorted({str(store) for store in selected["store_id"]}),
        item_count=int(selected["item_id"].nunique()),
        series_sha256=_series_digest(selected),
    )
    return summary


@dataclass
class _Staged:
    """Files written for one version, still under staging."""

    directory: Path
    holdout_start: str
    training_row_count: int
    locked_row_count: int
    checksums: dict[str, str]
    future_calendar: str | None


def _stage_artifacts(
    *,
    data_root: Path,
    staging: Path,
    version_id: str,
    development: pd.DataFrame,
    holdout: pd.DataFrame,
    holdout_start: str,
    calendar: pd.DataFrame,
    metadata: dict[str, Any],
) -> _Staged:
    out = staging / version_id
    published = f"processed/{version_id}"
    files: dict[str, tuple[Path, pd.DataFrame]] = {
        "trainable.parquet": (out / "trainable.parquet", development),
        "locked_holdout.parquet": (out / "locked_holdout.parquet", holdout),
    }
    last_observed = pd.to_datetime(holdout["date"]).max()
    known = calendar.loc[:, [c for c in REQUIRED_CALENDAR_COLUMNS if c in calendar.columns]]
    future = known.loc[pd.to_datetime(known["date"], errors="coerce") > last_observed]
    future_name: str | None = None
    if not future.empty:
        files["future_calendar.parquet"] = (out / "future_calendar.parquet", future)
        future_name = f"{published}/future_calendar.parquet"
    checksums: dict[str, str] = {}
    artifacts: dict[str, dict[str, Any]] = {}
    for name, (path, frame) in files.items():
        _write_parquet(path, frame)
        written = pd.read_parquet(path)
        if len(written) != len(frame):
            raise OSError(f"{name} holds {len(written)} rows after writing {len(frame)}")
        digest = sha256_file(path)
        checksums[f"{published}/{name}"] = digest
        artifacts[name] = {"sha256": digest, "rows": int(len(frame))}
    metadata = {**metadata, "artifacts": artifacts}
    metadata_path = out / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8")
    checksums[f"{published}/metadata.json"] = sha256_file(metadata_path)
    return _Staged(
        directory=out,
        holdout_start=holdout_start,
        training_row_count=int(len(development)),
        locked_row_count=int(len(holdout)),
        checksums=checksums,
        future_calendar=future_name,
    )


def ingest(request: IngestRequest) -> IngestionReport:
    """Ingest one profile. A repeated call with the same bytes returns the same version."""
    started = time.perf_counter()
    run_id = uuid.uuid4().hex
    config = request.config
    data_root = request.data_root.resolve()
    source_root = (request.source_root or request.data_root).resolve()
    paths = {
        "sales": resolve_inside_root(source_root, request.sales),
        "calendar": resolve_inside_root(source_root, request.calendar),
        "prices": resolve_inside_root(source_root, request.prices),
    }
    source_files = [_describe_source(role, path) for role, path in paths.items()]
    checksums = {entry["role"]: str(entry["checksum"]) for entry in source_files}
    key = _idempotency_key(request.profile, checksums, config)
    version_id = key[:16]
    ingested_at = datetime.now(UTC).isoformat(timespec="seconds")
    locks = data_root / "catalog" / "locks"
    staging = data_root / "staging" / run_id
    catalog = DatasetCatalog(data_root / "catalog" / "datasets.sqlite")
    stage = "started"
    _log("ingestion_started", run_id=run_id, dataset_version=version_id, profile=request.profile)
    catalog.start_run(run_id, key, version_id, request.profile)
    try:
        with file_lock(locks / f"{key}.lock"):
            existing = catalog.get_by_key(key)
            if existing is not None:
                stage = "reusing"
                verify_artifacts(data_root, existing)
                _record_attestation(catalog, request, version_id, run_id)
                catalog.update_run(run_id, status="REUSED", stage="done")
                _log("ingestion_reused", run_id=run_id, dataset_version=version_id)
                return existing

            stage = "reading"
            catalog.update_run(run_id, status="PROCESSING", stage=stage)
            read_started = time.perf_counter()
            ids = scan_series(paths["sales"], config.sales_chunk_rows)
            selected: pd.DataFrame | None = None
            keys: SeriesKeys | None = None
            duplicates_in_profile = 0
            duplicates_outside = 0
            if all(column in ids.frame.columns for column in SERIES_KEY):
                selected = select_sales(ids.frame, request.profile)
                keys = set(
                    zip(
                        selected["store_id"].astype(str),
                        selected["item_id"].astype(str),
                        strict=True,
                    )
                )
                duplicates_in_profile = int(selected.duplicated(subset=SERIES_KEY).sum())
                duplicates_total = int(ids.frame.duplicated(subset=SERIES_KEY).sum())
                duplicates_outside = duplicates_total - duplicates_in_profile
            _log(
                "profile_selection_completed",
                run_id=run_id,
                series=0 if selected is None else len(selected),
                scanned=ids.rows_scanned,
            )
            positions: set[int] | None = None
            if keys is not None:
                in_keys = _keys_of(ids.frame).isin(keys)
                positions = {int(row) for row in ids.frame.index[in_keys]}
            sales = read_sales(
                paths["sales"],
                keys,
                config.sales_chunk_rows,
                positions=positions,
                total_rows=ids.rows_scanned,
            )
            calendar = pd.read_csv(paths["calendar"])
            prices = read_prices(paths["prices"], keys, config.price_chunk_rows)
            _log(
                "source_read_completed",
                run_id=run_id,
                sales_rows=sales.rows_retained,
                price_rows_scanned=prices.rows_scanned,
                price_rows_retained=prices.rows_retained,
                seconds=round(time.perf_counter() - read_started, 3),
            )

            stage = "transforming"
            transform_started = time.perf_counter()
            transformed = transform_sales(sales.frame, calendar, prices.frame, request.profile)
            frame = transformed.frame
            _log(
                "transformation_completed",
                run_id=run_id,
                rows=len(frame),
                seconds=round(time.perf_counter() - transform_started, 3),
            )

            stage = "validating"
            catalog.update_run(run_id, status="VALIDATING", stage=stage)
            validate_started = time.perf_counter()
            boundary = _holdout_start(frame, config.holdout_days)
            development = (
                frame if boundary is None else frame.loc[pd.to_datetime(frame["date"]) < boundary]
            )
            holdout = (
                None if boundary is None else frame.loc[pd.to_datetime(frame["date"]) >= boundary]
            )
            assessment = assess_quality(
                frame,
                transformed.reasons,
                quarantine_series_fraction=config.quarantine_series_fraction,
                extreme_sales=config.extreme_sales,
                zero_fraction_warning=config.zero_fraction_warning,
                statistics_frame=development,
                holdout_frame=holdout,
                details={
                    "duplicate_price_identical": transformed.duplicate_price_identical,
                    "duplicate_price_conflicting": transformed.duplicate_price_conflicting,
                    "duplicate_series_in_profile": duplicates_in_profile,
                    "duplicate_series_outside_profile": duplicates_outside,
                },
            )
            if duplicates_outside:
                assessment.warnings.append("duplicate_series_outside_profile")
                if assessment.outcome == PASS:
                    assessment.outcome = PASS_WITH_WARNINGS
            trainable = assessment.outcome in TRAINABLE_OUTCOMES and not frame.empty
            if trainable and boundary is None:
                assessment.outcome = "FAIL"
                assessment.reasons.append("insufficient_history")
                trainable = False
            _log(
                "quality_validation_completed",
                run_id=run_id,
                outcome=assessment.outcome,
                reasons=",".join(assessment.reasons) or "-",
                seconds=round(time.perf_counter() - validate_started, 3),
            )
            selection = _selection(request.profile, selected)
            common: dict[str, Any] = {
                "request": request,
                "version_id": version_id,
                "key": key,
                "checksums": checksums,
                "transformed_frame": frame,
                "assessment": assessment,
                "unmapped_day_count": transformed.unmapped_day_count,
                "join_row_delta": transformed.join_row_delta,
                "started": started,
                "ingested_at": ingested_at,
                "source_files": source_files,
                "selection": selection,
                "validation_scope": {
                    "validation_scope": (
                        "full_dataset" if request.profile == "full" else "selected_profile"
                    ),
                    "profile": request.profile,
                    "full_dataset_validated": request.profile == "full",
                    "series_keys_checked": "every sales row",
                    "values_checked": "selected series only",
                    "sales_rows_scanned": ids.rows_scanned,
                    "sales_rows_retained": sales.rows_retained,
                    "price_rows_scanned": prices.rows_scanned,
                    "price_rows_retained": prices.rows_retained,
                    "sales_chunk_rows": config.sales_chunk_rows,
                    "price_chunk_rows": config.price_chunk_rows,
                },
            }
            staged: _Staged | None = None
            if trainable:
                assert holdout is not None and boundary is not None
                stage = "writing"
                catalog.update_run(run_id, status="VALIDATING", stage=stage)
                claim_staging(staging)
                metadata = {
                    "dataset_version": version_id,
                    "idempotency_key": key,
                    "code_version": CODE_VERSION,
                    "ingested_at": ingested_at,
                    "profile": request.profile,
                    "source": request.source,
                    "selection": {
                        **selection,
                        "series": [
                            {"store_id": str(store), "item_id": str(item)}
                            for store, item in sorted(
                                zip(selected["store_id"], selected["item_id"], strict=True)
                            )
                        ]
                        if selected is not None
                        else [],
                    },
                    "source_files": source_files,
                    "provenance": dict(request.provenance or {}),
                    "transformation": _transformation(config),
                    "validation_scope": common["validation_scope"],
                    "holdout_start": boundary.date().isoformat(),
                    "outcome": assessment.outcome,
                }
                staged = _stage_artifacts(
                    data_root=data_root,
                    staging=staging,
                    version_id=version_id,
                    development=development,
                    holdout=holdout,
                    holdout_start=boundary.date().isoformat(),
                    calendar=calendar,
                    metadata=metadata,
                )
            report = _assemble_report(**common, staged=staged)

            stage = "publishing"
            catalog.update_run(run_id, status="PUBLISHING", stage=stage)
            _require_unchanged(paths, source_files)
            with file_lock(locks / "publish.lock"):
                _sweep(data_root / "processed", catalog.version_ids())
                cleanup_staging(data_root)
                target = data_root / "processed" / version_id
                if staged is not None:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    staged.directory.replace(target)
                try:
                    stored = catalog.insert(report)
                except BaseException:
                    if staged is not None:
                        shutil.rmtree(target, ignore_errors=True)
                    raise
            _record_attestation(catalog, request, version_id, run_id)
            status = "READY" if stored.training_allowed else "REJECTED"
            catalog.update_run(run_id, status=status, stage="done")
            _log(
                "dataset_published" if status == "READY" else "dataset_rejected",
                run_id=run_id,
                dataset_version=version_id,
                outcome=stored.outcome,
                rows=stored.row_count,
                seconds=round(time.perf_counter() - started, 3),
            )
            return stored
    except BaseException as exc:
        catalog.update_run(
            run_id, status="FAILED", stage=stage, error=f"{type(exc).__name__}: {exc}"[:500]
        )
        _log("ingestion_failed", run_id=run_id, stage=stage, error=type(exc).__name__)
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        catalog.close()


def _require_unchanged(paths: dict[str, Path], recorded: list[dict[str, Any]]) -> None:
    """Hash the sources again. A change since the start refuses the whole run."""
    for entry in recorded:
        path = paths[str(entry["role"])]
        if path.stat().st_size != entry["size_bytes"] or sha256_file(path) != entry["checksum"]:
            raise SourceChangedError(f"{path.name} changed during ingestion; nothing was published")


def _record_attestation(
    catalog: DatasetCatalog, request: IngestRequest, version_id: str, run_id: str
) -> None:
    attestation = (request.provenance or {}).get("attestation")
    if not isinstance(attestation, dict):
        return
    catalog.record_attestation(
        dataset_version=version_id,
        run_id=run_id,
        attestation_type=str(attestation["type"]),
        accepted_rules_on=str(attestation["accepted_rules_on"]),
    )


def _transformation(config: IngestConfig) -> dict[str, Any]:
    return {
        "code_version": CODE_VERSION,
        "holdout_days": config.holdout_days,
        "quarantine_series_fraction": config.quarantine_series_fraction,
        "extreme_sales": config.extreme_sales,
        "zero_fraction_warning": config.zero_fraction_warning,
    }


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
    ingested_at: str,
    source_files: list[dict[str, Any]],
    selection: dict[str, Any],
    validation_scope: dict[str, Any],
    staged: _Staged | None = None,
) -> IngestionReport:
    frame = transformed_frame
    published = f"processed/{version_id}"
    holdout_start = staged.holdout_start if staged else None
    training_row_count = staged.training_row_count if staged else 0
    locked_row_count = staged.locked_row_count if staged else 0
    parquet_trainable = f"{published}/trainable.parquet" if staged else None
    parquet_holdout = f"{published}/locked_holdout.parquet" if staged else None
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
        ingested_at=ingested_at,
        source_files=source_files,
        selection=selection,
        transformation=_transformation(request.config),
        validation_scope=validation_scope,
        quality_details=dict(assessment.details),
        provenance=dict(request.provenance or {}),
        artifact_checksums=dict(staged.checksums) if staged else {},
        parquet_future_calendar=staged.future_calendar if staged else None,
        metadata_path=f"{published}/metadata.json" if staged else None,
    )
