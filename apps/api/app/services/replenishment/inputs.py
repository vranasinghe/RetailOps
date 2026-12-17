"""Explicit decision snapshots. All monetary amounts are integer minor currency units."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Count = Annotated[int, Field(strict=True, ge=0, le=10_000_000)]
Positive = Annotated[int, Field(strict=True, gt=0, le=10_000_000)]
Label = Annotated[str, Field(min_length=1, max_length=64)]
Days = Annotated[int, Field(strict=True, ge=0, le=89)]
Demand = Annotated[float, Field(ge=0, le=10_000_000)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Lot(Input):
    batch_id: Label
    units: Positive
    expires: date


class Receipt(Input):
    po_id: Label
    ordered: Positive
    received: Count = 0
    due: date
    expires: date | None = None

    @property
    def open_units(self) -> int:
        return self.ordered - self.received


class Supplier(Input):
    supplier_id: Label
    lead_days: Days
    lead_history: list[Days] = Field(default_factory=list, max_length=365)
    lead_sd: float | None = Field(default=None, ge=0, le=89)
    on_time: Count | None = None
    deliveries: Positive | None = None
    minimum: Count = 1
    maximum: Count
    pack: Positive = 1
    available: bool
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        default_factory=lambda: list(range(7)), max_length=7
    )

    @model_validator(mode="after")
    def evidence(self) -> Self:
        if (self.on_time is None) != (self.deliveries is None) or (self.on_time or 0) > (
            self.deliveries or 0
        ):
            raise ValueError("provide paired on-time and total counts with on-time <= total")
        if self.lead_sd is not None and self.lead_history:
            raise ValueError("choose historical leads or a lead deviation")
        return self


class Costs(Input):
    unit: Count
    ordering: Count = 0
    freight: Count = 0
    holding_daily: Count = 0
    stockout: Count = 0
    lost_margin: Count = 0
    expiry: Count = 0
    disposal: Count = 0


class Path(Input):
    lead_days: Days
    demand: list[Demand] = Field(min_length=1, max_length=90)


class Plan(Input):
    item_id: Label
    store_id: Label
    source: Literal["simulated", "recorded"]
    model_version: Label
    as_of: date
    on_hand: Count
    backorders: Count = 0
    reserved: Count = 0
    reserved_in_backorders: Count = 0
    stock_floor: Count = 0
    lots: list[Lot] = Field(default_factory=list, max_length=40)
    orders: list[Receipt] = Field(default_factory=list, max_length=40)
    supplier: Supplier
    costs: Costs
    budget: int = Field(strict=True, ge=0, le=10**13)
    capacity: Count
    space_per_unit: Positive = 1
    storage_compatible: bool = True
    shelf_days: Positive | None = None
    daily_forecast: list[Demand] = Field(min_length=1, max_length=90)
    history: list[Demand] = Field(default_factory=list, max_length=730)
    forecast_sd: Demand | None = None
    paths: list[Path] = Field(default_factory=list, max_length=30)
    fixed_safety: Count = 0
    review_days: Positive = 7
    review: Literal["continuous", "periodic"] = "periodic"
    importance: Literal["A", "B", "C"] = "B"
    service_level: float | None = Field(default=None, ge=0.5, lt=1)
    minimum_fill: float = Field(default=0, ge=0, le=1)
    ttl_hours: int = Field(default=24, ge=1, le=168)

    @property
    def commitments(self) -> int:
        return self.reserved + self.backorders - self.reserved_in_backorders

    @property
    def outstanding(self) -> int:
        return sum(po.open_units for po in self.orders)

    @property
    def position(self) -> int:
        return self.on_hand + self.outstanding - self.commitments

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.as_of.year > 9998:
            raise ValueError("invalid planning date")
        if self.reserved > self.on_hand or self.reserved_in_backorders > min(
            self.reserved, self.backorders
        ):
            raise ValueError("invalid reservation or duplicate commitment count")
        if len({p.po_id for p in self.orders}) != len(self.orders):
            raise ValueError("duplicate purchase order")
        if len({b.batch_id for b in self.lots}) != len(self.lots):
            raise ValueError("duplicate batch")
        if self.lots and sum(b.units for b in self.lots) != self.on_hand:
            raise ValueError("lot quantities must reconcile with on-hand stock")
        if self.shelf_days and self.on_hand and not self.lots:
            raise ValueError("perishable stock needs dated lots")
        for po in self.orders:
            if po.open_units < 0 or (po.open_units and po.due <= self.as_of):
                raise ValueError("check received units and update overdue open purchase orders")
            if po.open_units and (
                po.expires is not None
                and po.expires < po.due
                or self.shelf_days
                and po.expires is None
            ):
                raise ValueError("open perishable receipts need valid expiry dates")
        horizon = len(self.daily_forecast)
        if any(len(s.demand) != horizon for s in self.paths):
            raise ValueError("scenario lengths must match forecast")
        if (
            horizon
            < max([self.supplier.lead_days] + [p.lead_days for p in self.paths]) + self.review_days
        ):
            raise ValueError("provide daily forecasts through lead time plus review days")
        if len(self.history) < 2 and self.forecast_sd is None and not self.paths:
            raise ValueError("provide demand history, forecast deviation or scenarios")
        return self
