"""SQLite dataset catalog.

Phase 02 has no PostgreSQL service. This file is the dataset-version store until
the application database exists. Writes use a transaction. The table does not
claim to be the PostgreSQL schema.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# Seconds a connection waits for another writer before raising "database is locked".
BUSY_TIMEOUT_SECONDS = 60.0


@dataclass
class IngestionReport:
    """Machine-readable result of one ingestion."""

    dataset_version: str
    idempotency_key: str
    outcome: str
    profile: str
    source: str
    license_note: str
    code_version: str
    file_checksums: dict[str, str]
    reasons: list[str]
    warnings: list[str]
    row_count: int
    series_count: int
    item_count: int
    store_count: int
    null_counts: dict[str, int]
    duplicate_key_count: int
    negative_sales_count: int
    negative_price_count: int
    unmapped_day_count: int
    join_row_delta: int
    missing_price_count: int
    zero_sales_count: int
    gap_series_count: int
    date_min: str | None
    date_max: str | None
    holdout_start: str | None
    training_row_count: int
    locked_row_count: int
    duration_seconds: float
    training_allowed: bool
    parquet_trainable: str | None
    parquet_holdout: str | None
    # Added in phase02.2. Reports stored before then read back with these defaults.
    ingested_at: str | None = None
    source_files: list[dict[str, Any]] = field(default_factory=list)
    selection: dict[str, Any] = field(default_factory=dict)
    transformation: dict[str, Any] = field(default_factory=dict)
    validation_scope: dict[str, Any] = field(default_factory=dict)
    quality_details: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    artifact_checksums: dict[str, str] = field(default_factory=dict)
    parquet_future_calendar: str | None = None
    metadata_path: str | None = None


class DatasetCatalog:
    """Transactional registry of dataset versions for one data root."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path, timeout=BUSY_TIMEOUT_SECONDS)
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dataset_versions (
                    dataset_version TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    outcome TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                )
                """
            )
            # One row per ingestion call. A repeated call adds a run, never a version.
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ingestion_runs (
                    run_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL,
                    dataset_version TEXT NOT NULL,
                    profile TEXT NOT NULL,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    error TEXT,
                    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    finished_at TEXT
                )
                """
            )
            # Rules attestations are stored per run. They are not part of dataset identity.
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS attestations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset_version TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    attestation_type TEXT NOT NULL,
                    accepted_rules_on TEXT NOT NULL,
                    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                )
                """
            )

    def close(self) -> None:
        self._conn.close()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM dataset_versions").fetchone()
        if row is None:
            return 0
        return int(row["n"])

    def version_ids(self) -> set[str]:
        rows = self._conn.execute("SELECT dataset_version FROM dataset_versions").fetchall()
        return {str(row["dataset_version"]) for row in rows}

    def list_reports(self) -> list[IngestionReport]:
        rows = self._conn.execute(
            "SELECT report_json FROM dataset_versions ORDER BY created_at, dataset_version"
        ).fetchall()
        return [IngestionReport(**json.loads(str(row["report_json"]))) for row in rows]

    def get_by_version(self, dataset_version: str) -> IngestionReport | None:
        row = self._conn.execute(
            "SELECT report_json FROM dataset_versions WHERE dataset_version = ?",
            (dataset_version,),
        ).fetchone()
        if row is None:
            return None
        payload = json.loads(str(row["report_json"]))
        return IngestionReport(**payload)

    def latest_trainable(self) -> IngestionReport | None:
        rows = self._conn.execute(
            "SELECT report_json FROM dataset_versions ORDER BY created_at"
        ).fetchall()
        chosen: IngestionReport | None = None
        for row in rows:
            report = IngestionReport(**json.loads(str(row["report_json"])))
            if report.training_allowed and report.parquet_trainable:
                chosen = report
        return chosen

    def get_by_key(self, idempotency_key: str) -> IngestionReport | None:
        row = self._conn.execute(
            "SELECT report_json FROM dataset_versions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if row is None:
            return None
        payload = json.loads(str(row["report_json"]))
        return IngestionReport(**payload)

    def insert(self, report: IngestionReport) -> IngestionReport:
        """Insert the report. A duplicate key returns the stored report."""
        body = json.dumps(asdict(report), sort_keys=True)
        try:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO dataset_versions (
                        dataset_version, idempotency_key, outcome, report_json
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (report.dataset_version, report.idempotency_key, report.outcome, body),
                )
        except sqlite3.IntegrityError:
            existing = self.get_by_key(report.idempotency_key)
            if existing is None:
                raise
            return existing
        return report

    def start_run(
        self, run_id: str, idempotency_key: str, dataset_version: str, profile: str
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO ingestion_runs (
                    run_id, idempotency_key, dataset_version, profile, status, stage
                )
                VALUES (?, ?, ?, ?, 'PROCESSING', 'started')
                """,
                (run_id, idempotency_key, dataset_version, profile),
            )

    def update_run(self, run_id: str, *, status: str, stage: str, error: str | None = None) -> None:
        finished = status not in {"PROCESSING", "VALIDATING", "PUBLISHING"}
        with self._conn:
            self._conn.execute(
                """
                UPDATE ingestion_runs
                SET status = ?, stage = ?, error = ?,
                    finished_at = CASE WHEN ? THEN strftime('%Y-%m-%dT%H:%M:%fZ', 'now') END
                WHERE run_id = ?
                """,
                (status, stage, error, finished, run_id),
            )

    def runs(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM ingestion_runs ORDER BY started_at, rowid"
        ).fetchall()
        return [dict(row) for row in rows]

    def record_attestation(
        self, *, dataset_version: str, run_id: str, attestation_type: str, accepted_rules_on: str
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO attestations (
                    dataset_version, run_id, attestation_type, accepted_rules_on
                )
                VALUES (?, ?, ?, ?)
                """,
                (dataset_version, run_id, attestation_type, accepted_rules_on),
            )

    def attestations(self) -> list[dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM attestations ORDER BY id").fetchall()
        return [dict(row) for row in rows]
