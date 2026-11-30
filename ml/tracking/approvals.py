"""SQLite audit of approval decisions. This is the application record, not the MLflow store."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ApprovalRow:
    decision_id: int
    registered_model: str
    model_version: str
    run_id: str
    dataset_version: str
    feature_pipeline_version: str
    decision: str
    approver: str | None
    reason: str
    metric_snapshot: dict[str, Any]
    dataset_checksum: str
    gate_report: dict[str, Any]


class ApprovalStore:
    """Durable decisions for one local or deployed registry."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS model_approvals (
                id INTEGER PRIMARY KEY,
                registered_model TEXT NOT NULL,
                model_version TEXT NOT NULL,
                run_id TEXT NOT NULL,
                dataset_version TEXT NOT NULL,
                feature_pipeline_version TEXT NOT NULL,
                decision TEXT NOT NULL,
                approver TEXT,
                reason TEXT NOT NULL,
                metric_snapshot_json TEXT NOT NULL,
                dataset_checksum TEXT NOT NULL,
                gate_report_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                decided_at TEXT
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def record(
        self,
        *,
        registered_model: str,
        model_version: str,
        run_id: str,
        dataset_version: str,
        feature_pipeline_version: str,
        decision: str,
        approver: str | None,
        reason: str,
        metric_snapshot: dict[str, Any],
        dataset_checksum: str,
        gate_report: dict[str, Any],
    ) -> ApprovalRow:
        now = datetime.now(UTC).isoformat()
        decided = now if decision != "pending_approval" else None
        cursor = self._conn.execute(
            """
            INSERT INTO model_approvals (
                registered_model, model_version, run_id, dataset_version,
                feature_pipeline_version, decision, approver, reason,
                metric_snapshot_json, dataset_checksum, gate_report_json,
                created_at, decided_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                registered_model,
                model_version,
                run_id,
                dataset_version,
                feature_pipeline_version,
                decision,
                approver,
                reason,
                json.dumps(metric_snapshot, sort_keys=True),
                dataset_checksum,
                json.dumps(gate_report, sort_keys=True),
                now,
                decided,
            ),
        )
        self._conn.commit()
        row_id = int(cursor.lastrowid or 0)
        stored = self.get(row_id)
        if stored is None:
            raise RuntimeError("approval insert was not readable")
        return stored

    def update_decision(self, decision_id: int, decision: str, reason: str) -> None:
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            """
            UPDATE model_approvals
            SET decision = ?, reason = ?, decided_at = ?
            WHERE id = ?
            """,
            (decision, reason, now, decision_id),
        )
        self._conn.commit()

    def get(self, decision_id: int) -> ApprovalRow | None:
        row = self._conn.execute(
            "SELECT * FROM model_approvals WHERE id = ?",
            (decision_id,),
        ).fetchone()
        if row is None:
            return None
        return self._from_row(row)

    def latest_for_version(self, registered_model: str, model_version: str) -> ApprovalRow | None:
        row = self._conn.execute(
            """
            SELECT * FROM model_approvals
            WHERE registered_model = ? AND model_version = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (registered_model, model_version),
        ).fetchone()
        if row is None:
            return None
        return self._from_row(row)

    def _from_row(self, row: sqlite3.Row) -> ApprovalRow:
        return ApprovalRow(
            decision_id=int(row["id"]),
            registered_model=str(row["registered_model"]),
            model_version=str(row["model_version"]),
            run_id=str(row["run_id"]),
            dataset_version=str(row["dataset_version"]),
            feature_pipeline_version=str(row["feature_pipeline_version"]),
            decision=str(row["decision"]),
            approver=None if row["approver"] is None else str(row["approver"]),
            reason=str(row["reason"]),
            metric_snapshot=json.loads(str(row["metric_snapshot_json"])),
            dataset_checksum=str(row["dataset_checksum"]),
            gate_report=json.loads(str(row["gate_report_json"])),
        )
