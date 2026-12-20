"""Application tables for identity, forecasts, inventory, and deployments."""

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[str] = mapped_column(String(40))


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40))


class LoginAttemptRow(Base):
    __tablename__ = "login_attempts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    client_key: Mapped[str] = mapped_column(String(128))
    success: Mapped[int] = mapped_column()
    attempted_at: Mapped[str] = mapped_column(String(40))


class AuditEventRow(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64))
    target: Mapped[str] = mapped_column(String(256))
    request_id: Mapped[str] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[str] = mapped_column(String(40))


class ForecastJobRow(Base):
    __tablename__ = "forecast_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(32))
    dataset_version: Mapped[str] = mapped_column(String(64))
    origin: Mapped[str] = mapped_column(String(40))
    horizons: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(128))
    model_version: Mapped[str] = mapped_column(String(32))
    feature_pipeline_version: Mapped[str] = mapped_column(String(64))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    finished_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class ForecastTask(Base):
    __tablename__ = "forecast_tasks"

    job_id: Mapped[str] = mapped_column(ForeignKey("forecast_jobs.id"), primary_key=True)
    fingerprint: Mapped[str | None] = mapped_column(String(64), unique=True)
    filters: Mapped[str] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(default=0)
    ready: Mapped[float] = mapped_column(index=True)
    done: Mapped[int] = mapped_column(default=0)
    total: Mapped[int] = mapped_column(default=0)
    failure: Mapped[str | None] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(128))


class ForecastRow(Base):
    __tablename__ = "forecast_rows"
    __table_args__ = (Index("ix_forecast_page", "job_id", "id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("forecast_jobs.id"))
    item_id: Mapped[str] = mapped_column(String(64))
    store_id: Mapped[str] = mapped_column(String(64))
    origin_date: Mapped[str] = mapped_column(String(40))
    target_date: Mapped[str] = mapped_column(String(40))
    horizon: Mapped[int] = mapped_column()
    prediction: Mapped[float] = mapped_column()
    model_version: Mapped[str] = mapped_column(String(32))
    dataset_version: Mapped[str] = mapped_column(String(64))
    feature_pipeline_version: Mapped[str] = mapped_column(String(64))


class InventoryRow(Base):
    __tablename__ = "inventory_positions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64))
    store_id: Mapped[str] = mapped_column(String(64))
    on_hand: Mapped[float | None] = mapped_column(nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(nullable=True)
    safety_stock: Mapped[float | None] = mapped_column(nullable=True)
    source: Mapped[str] = mapped_column(String(32))
    as_of: Mapped[str] = mapped_column(String(40))


class DeploymentRow(Base):
    __tablename__ = "deployments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(32))
    previous_champion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    health_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[str] = mapped_column(String(128))
    decided_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    rollback_of: Mapped[str | None] = mapped_column(String(32), nullable=True)


class PipelineRequestRow(Base):
    __tablename__ = "pipeline_requests"
    __table_args__ = (Index("ix_pipeline_requests_flow_key", "flow_name", "idempotency_key"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    flow_name: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32))
    prefect_flow_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    requested_by: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[str] = mapped_column(String(40))


class RecommendationRow(Base):
    __tablename__ = "inventory_recommendations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    revision: Mapped[int] = mapped_column()
    state: Mapped[str] = mapped_column(String(16))
    snapshot: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(Text)
    changes: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str] = mapped_column(String(40))
