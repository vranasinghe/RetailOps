"""Retraining decisions. One bad window and an active run do not start training."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ml.monitoring.policy import MonitoringPolicy
from ml.monitoring.store import MonitoringStore


def _consecutive(store: MonitoringStore, kind: str, field: str) -> int:
    count = 0
    for report in reversed(store.list_reports(kind)):
        if report.get(field) is True:
            count += 1
        else:
            break
    return count


def _last_request_time(store: MonitoringStore) -> datetime | None:
    rows = store.list_retrains()
    requested = [row for row in rows if row["status"] == "requested"]
    if not requested:
        return None
    return datetime.fromisoformat(requested[-1]["created_at"])


def consider_retrain(
    store: MonitoringStore,
    policy: MonitoringPolicy,
    *,
    reason: str,
    new_rows: int,
    already_running: bool,
    manual_override: bool,
    now: datetime | None = None,
) -> dict[str, str]:
    """Record a request or a refusal. This function does not move a model alias."""
    moment = now or datetime.now(UTC)
    if already_running:
        request_id = store.save_retrain(reason, "active_run", "a retraining run is already open")
        return {"id": request_id, "status": "active_run", "changes_champion": "false"}
    if new_rows < policy.min_new_rows:
        request_id = store.save_retrain(reason, "insufficient_data", "not enough new rows")
        return {"id": request_id, "status": "insufficient_data", "changes_champion": "false"}
    if reason == "performance_degradation":
        hits = _consecutive(store, "performance", "performance_degraded")
        if hits < policy.consecutive_windows:
            request_id = store.save_retrain(
                reason,
                "not_confirmed",
                "one window is not confirmed degradation",
            )
            return {"id": request_id, "status": "not_confirmed", "changes_champion": "false"}
    if reason == "sustained_drift":
        hits = _consecutive(store, "drift", "data_drift_detected")
        if hits < policy.consecutive_windows:
            request_id = store.save_retrain(reason, "not_sustained", "drift is not sustained")
            return {"id": request_id, "status": "not_sustained", "changes_champion": "false"}
    last = _last_request_time(store)
    if last is not None and not manual_override:
        if moment - last < timedelta(hours=policy.cooldown_hours):
            request_id = store.save_retrain(
                reason,
                "cooldown",
                "automatic reason is inside the cooldown",
            )
            return {"id": request_id, "status": "cooldown", "changes_champion": "false"}
    detail = "manual override" if manual_override else "trigger accepted"
    request_id = store.save_retrain(reason, "requested", detail)
    return {"id": request_id, "status": "requested", "changes_champion": "false"}
