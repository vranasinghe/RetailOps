"""SQLite persistence for reports, alerts, and retraining requests."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


def _now() -> str:
    return datetime.now(UTC).isoformat()


class MonitoringStore:
    """File-backed monitoring history. MLflow rows are not copied here."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._connection = sqlite3.connect(path)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id TEXT PRIMARY KEY,
                report_id TEXT,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                acknowledged_by TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS retrain_requests (
                id TEXT PRIMARY KEY,
                reason TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def save_report(self, kind: str, body: dict[str, object]) -> str:
        report_id = uuid4().hex
        self._connection.execute(
            "INSERT INTO reports (id, kind, body, created_at) VALUES (?, ?, ?, ?)",
            (report_id, kind, json.dumps(body, sort_keys=True), _now()),
        )
        self._connection.commit()
        return report_id

    def latest(self, kind: str) -> dict[str, object] | None:
        row = self._connection.execute(
            """
            SELECT id, body, created_at
            FROM reports
            WHERE kind = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (kind,),
        ).fetchone()
        if row is None:
            return None
        body = json.loads(str(row["body"]))
        if not isinstance(body, dict):
            return None
        body["id"] = str(row["id"])
        body["created_at"] = str(row["created_at"])
        return body

    def list_reports(self, kind: str) -> list[dict[str, object]]:
        rows = self._connection.execute(
            "SELECT id, body, created_at FROM reports WHERE kind = ? ORDER BY created_at",
            (kind,),
        ).fetchall()
        found: list[dict[str, object]] = []
        for row in rows:
            body = json.loads(str(row["body"]))
            if isinstance(body, dict):
                body["id"] = str(row["id"])
                body["created_at"] = str(row["created_at"])
                found.append(body)
        return found

    def add_alert(self, report_id: str, category: str, message: str) -> str:
        alert_id = uuid4().hex
        self._connection.execute(
            """
            INSERT INTO alerts (
                id, report_id, category, message, status, acknowledged_by, created_at
            )
            VALUES (?, ?, ?, ?, 'open', NULL, ?)
            """,
            (alert_id, report_id, category, message, _now()),
        )
        self._connection.commit()
        return alert_id

    def list_alerts(self) -> list[dict[str, str | None]]:
        rows = self._connection.execute(
            """
            SELECT id, report_id, category, message, status, acknowledged_by, created_at
            FROM alerts
            ORDER BY created_at
            """
        ).fetchall()
        return [
            {
                "id": str(row["id"]),
                "report_id": None if row["report_id"] is None else str(row["report_id"]),
                "category": str(row["category"]),
                "message": str(row["message"]),
                "status": str(row["status"]),
                "acknowledged_by": None
                if row["acknowledged_by"] is None
                else str(row["acknowledged_by"]),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]

    def acknowledge(self, alert_id: str, actor: str) -> bool:
        cursor = self._connection.execute(
            """
            UPDATE alerts
            SET status = 'acknowledged', acknowledged_by = ?
            WHERE id = ? AND status = 'open'
            """,
            (actor, alert_id),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def save_retrain(self, reason: str, status: str, detail: str) -> str:
        request_id = uuid4().hex
        self._connection.execute(
            """
            INSERT INTO retrain_requests (id, reason, status, detail, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (request_id, reason, status, detail, _now()),
        )
        self._connection.commit()
        return request_id

    def list_retrains(self) -> list[dict[str, str]]:
        rows = self._connection.execute(
            """
            SELECT id, reason, status, detail, created_at
            FROM retrain_requests
            ORDER BY created_at
            """
        ).fetchall()
        return [
            {
                "id": str(row["id"]),
                "reason": str(row["reason"]),
                "status": str(row["status"]),
                "detail": str(row["detail"]),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]
