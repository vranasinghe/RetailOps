"""Pydantic bodies for the versioned API."""

from datetime import date

from pydantic import BaseModel, Field


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class UserBody(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=8, max_length=256)
    role: str = Field(pattern="^(administrator|ml_engineer|business_analyst|viewer)$")


class ForecastBody(BaseModel):
    stores: list[str] = Field(default_factory=list, max_length=100)
    categories: list[str] = Field(default_factory=list, max_length=50)
    products: list[str] = Field(default_factory=list, max_length=500)
    dataset_version: str = Field(min_length=1, max_length=64)
    origin: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    horizons: list[int] = Field(default_factory=lambda: [7], min_length=1, max_length=3)


class InventoryBody(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)
    store_id: str = Field(min_length=1, max_length=64)
    on_hand: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    lead_time_days: int | None = Field(default=None, ge=0, le=365)
    safety_stock: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    source: str = Field(pattern="^(synthetic|recorded)$")
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class PipelineBody(BaseModel):
    flow_name: str = Field(min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=128)
    parameters: dict[str, str] = Field(default_factory=dict)


class DeploymentBody(BaseModel):
    model_name: str = Field(default="retailops-demand", min_length=1, max_length=128)
    version: str = Field(pattern=r"^[1-9][0-9]{0,31}$")


class RollbackBody(BaseModel):
    version: str = Field(pattern=r"^[1-9][0-9]{0,31}$")


class PerformanceBody(BaseModel):
    """`clock` is the last released day to score. Omit it to use the newest released day."""

    clock: date | None = None
