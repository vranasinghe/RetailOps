"""Application record of pipeline runs.

Prefect keeps task logs. This table keeps the run id, the Prefect flow-run id,
status, the artifact reference, and the failure reason.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from pipelines.process import pid_alive

RUNNING = "running"
COMPLETED = "completed"
FAILED = "failed"


@dataclass
class PipelineRun:
    """One application-level flow execution."""

    id: str
    flow_name: str
    idempotency_key: str
    prefect_flow_run_id: str | None
    status: str
    failure_reason: str | None
    artifact_ref: str | None
    worker_pid: int | None
    stage: str
    result_json: str | None
    created_at: str
    updated_at: str
    reused: bool = False


class PipelineStore:
    """SQLite run index. One file is the local stand-in for the application table."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                id TEXT PRIMARY KEY,
                flow_name TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                prefect_flow_run_id TEXT,
                status TEXT NOT NULL,
                failure_reason TEXT,
                artifact_ref TEXT,
                worker_pid INTEGER,
                stage TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                UNIQUE (flow_name, idempotency_key)
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def get(self, run_id: str) -> PipelineRun | None:
        self._conn.commit()
        row = self._conn.execute(
            "SELECT * FROM pipeline_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        return None if row is None else _from_row(row)

    def get_by_key(self, flow_name: str, idempotency_key: str) -> PipelineRun | None:
        self._conn.commit()
        return self._by_key(flow_name, idempotency_key)

    def list_runs(self) -> list[PipelineRun]:
        self._conn.commit()
        rows = self._conn.execute("SELECT * FROM pipeline_runs ORDER BY created_at, id").fetchall()
        return [_from_row(row) for row in rows]

    def begin(
        self,
        flow_name: str,
        idempotency_key: str,
        worker_pid: int,
        *,
        single_flight: bool,
    ) -> tuple[PipelineRun, bool]:
        """Insert a running row. A repeated key returns the original row."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                if single_flight:
                    active = self._active(flow_name)
                    if active is not None:
                        self._conn.commit()
                        return active, False
                existing = self._by_key(flow_name, idempotency_key)
                if existing is not None:
                    self._conn.commit()
                    return existing, False
                run_id = uuid4().hex
                self._conn.execute(
                    """
                    INSERT INTO pipeline_runs (
                        id, flow_name, idempotency_key, status, worker_pid, stage
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (run_id, flow_name, idempotency_key, RUNNING, worker_pid, "starting"),
                )
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
        created = self.get(run_id)
        if created is None:
            raise RuntimeError("pipeline run insert was not readable")
        return created, True

    def mark_stage(self, run_id: str, stage: str) -> None:
        self._conn.execute(
            """
            UPDATE pipeline_runs
            SET stage = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (stage, run_id),
        )
        self._conn.commit()

    def complete(
        self,
        run_id: str,
        prefect_flow_run_id: str | None,
        artifact_ref: str | None,
        result_json: str | None,
    ) -> None:
        self._conn.execute(
            """
            UPDATE pipeline_runs
            SET status = ?, prefect_flow_run_id = ?, artifact_ref = ?, result_json = ?,
                failure_reason = NULL, stage = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (COMPLETED, prefect_flow_run_id, artifact_ref, result_json, "finished", run_id),
        )
        self._conn.commit()

    def fail(
        self,
        run_id: str,
        reason: str,
        prefect_flow_run_id: str | None,
    ) -> None:
        self._conn.execute(
            """
            UPDATE pipeline_runs
            SET status = ?,
                failure_reason = ?,
                prefect_flow_run_id = COALESCE(?, prefect_flow_run_id),
                stage = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (FAILED, reason, prefect_flow_run_id, "failed", run_id),
        )
        self._conn.commit()

    def reconcile(self) -> list[PipelineRun]:
        """Mark running rows failed when their worker process is gone."""
        changed: list[PipelineRun] = []
        rows = self._conn.execute(
            "SELECT * FROM pipeline_runs WHERE status = ?",
            (RUNNING,),
        ).fetchall()
        for row in rows:
            current = _from_row(row)
            pid = current.worker_pid
            if pid is None or pid_alive(pid):
                continue
            reason = f"worker process {pid} exited before the flow finished"
            self.fail(current.id, reason, current.prefect_flow_run_id)
            updated = self.get(current.id)
            if updated is not None:
                changed.append(updated)
        return changed

    def _active(self, flow_name: str) -> PipelineRun | None:
        row = self._conn.execute(
            """
            SELECT * FROM pipeline_runs
            WHERE flow_name = ? AND status = ?
            ORDER BY created_at
            LIMIT 1
            """,
            (flow_name, RUNNING),
        ).fetchone()
        return None if row is None else _from_row(row)

    def _by_key(self, flow_name: str, idempotency_key: str) -> PipelineRun | None:
        row = self._conn.execute(
            """
            SELECT * FROM pipeline_runs
            WHERE flow_name = ? AND idempotency_key = ?
            """,
            (flow_name, idempotency_key),
        ).fetchone()
        return None if row is None else _from_row(row)


def _from_row(row: sqlite3.Row) -> PipelineRun:
    pid = row["worker_pid"]
    return PipelineRun(
        id=str(row["id"]),
        flow_name=str(row["flow_name"]),
        idempotency_key=str(row["idempotency_key"]),
        prefect_flow_run_id=(
            None if row["prefect_flow_run_id"] is None else str(row["prefect_flow_run_id"])
        ),
        status=str(row["status"]),
        failure_reason=None if row["failure_reason"] is None else str(row["failure_reason"]),
        artifact_ref=None if row["artifact_ref"] is None else str(row["artifact_ref"]),
        worker_pid=None if pid is None else int(pid),
        stage=str(row["stage"]),
        result_json=None if row["result_json"] is None else str(row["result_json"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )
