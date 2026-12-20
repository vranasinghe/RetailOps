"""Classify a store assortment from its observed demand and unit value."""

from __future__ import annotations

from statistics import fmean, pstdev
from typing import Any, Self

from pydantic import Field, model_validator

from app.services.replenishment.inputs import Count, Demand, Input, Label

SERVICE = {"A": 0.98, "B": 0.95, "C": 0.90}


class Series(Input):
    item_id: Label
    unit_cost: Count
    history: list[Demand] = Field(min_length=2, max_length=730)


class Assortment(Input):
    store_id: Label
    series: list[Series] = Field(min_length=1, max_length=500)
    a: float = Field(default=0.8, gt=0, lt=1)
    b: float = Field(default=0.95, gt=0, lt=1)
    x: float = Field(default=0.5, ge=0)
    y: float = Field(default=1.0, gt=0)
    intermittent: float = Field(default=1.32, gt=1)

    @model_validator(mode="after")
    def thresholds(self) -> Self:
        if (
            self.a >= self.b
            or self.x >= self.y
            or len(set(i.item_id for i in self.series)) != len(self.series)
        ):
            raise ValueError("expected ascending thresholds and distinct item ids")
        return self


def classify(data: Assortment) -> list[dict[str, Any]]:
    def annual(s: Series) -> float:
        return fmean(s.history) * 365 * s.unit_cost

    total = sum(map(annual, data.series))
    running = 0.0
    result = []
    for s in sorted(data.series, key=lambda item: (-annual(item), item.item_id)):
        value = annual(s)
        share = running / total if total else 1.0
        importance = "A" if share < data.a else "B" if share < data.b else "C"
        running += value
        mean = fmean(s.history)
        cv = pstdev(s.history) / mean if mean else None
        hits = sum(v > 0 for v in s.history)
        adi = len(s.history) / hits if hits else None
        predictability = (
            "Z"
            if cv is None or cv > data.y or (adi and adi >= data.intermittent)
            else "X"
            if cv <= data.x
            else "Y"
        )
        interval = {"A": 3, "B": 7, "C": 14}[importance]
        result.append(
            dict(
                item_id=s.item_id,
                store_id=data.store_id,
                annual_value=value,
                cv=cv,
                adi=adi,
                classification=importance + predictability,
                service_level=SERVICE[importance],
                review_days=max(1, interval // 2) if predictability == "Z" else interval,
            )
        )
    return result
