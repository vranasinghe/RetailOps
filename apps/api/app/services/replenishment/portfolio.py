"""Exact, bounded case allocation across a shared purchasing and storage envelope."""

from __future__ import annotations

import math
from typing import Any, Self

from pydantic import Field, model_validator

from app.services.replenishment.engine import plan
from app.services.replenishment.inputs import Count, Input, Plan


class Portfolio(Input):
    plans: list[Plan] = Field(min_length=1, max_length=12)
    budget: int = Field(strict=True, ge=0, le=10**13)
    capacity: Count

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({(p.item_id, p.store_id) for p in self.plans}) != len(self.plans):
            raise ValueError("duplicate item and store")
        if len({(p.as_of, p.source) for p in self.plans}) != 1:
            raise ValueError("do not mix snapshot dates or simulated and recorded plans")
        return self


def allocate(body: Portfolio) -> dict[str, Any]:
    # State = (total spend, sum of peak spaces). Preserve only the cheapest path
    # for identical resource usage. Stop explicitly instead of dropping alternatives.
    frontier: dict[tuple[int, int], tuple[float, list[dict[str, Any]]]] = {(0, 0): (0.0, [])}
    visited = 0
    for p in body.plans:
        choices: list[dict[str, Any]] = []
        result = plan(p, options=choices)
        if not choices:
            return dict(
                status=result["status"],
                explanation=result["explanation"],
                item_id=p.item_id,
                store_id=p.store_id,
                allocations=[],
            )
        next_states: dict[tuple[int, int], tuple[float, list[dict[str, Any]]]] = {}
        visited += len(frontier) * len(choices)
        if visited > 100000:
            return dict(
                status="optimization_failed",
                explanation="Shared search limit exceeded",
                allocations=[],
            )
        for (cash, space), (cost, items) in frontier.items():
            for option in choices:
                key = cash + option["spend"], space + math.ceil(option["peak_space"])
                if key[0] > body.budget or key[1] > body.capacity:
                    continue
                price = cost + option["expected_cost"]
                if key not in next_states or price < next_states[key][0]:
                    line = dict(
                        item_id=p.item_id,
                        store_id=p.store_id,
                        model_version=p.model_version,
                        inventory_position=p.position,
                        required_units=result["constraints"]["required_units"],
                        **option,
                    )
                    next_states[key] = (price, [*items, line])
        if not next_states:
            return dict(
                status="infeasible",
                explanation="Shared budget or peak capacity exceeded",
                allocations=[],
            )
        frontier = next_states
    key = min(frontier, key=lambda k: (frontier[k][0], k))
    price, items = frontier[key]
    return dict(
        status="planned",
        expected_cost=price,
        spend=key[0],
        peak_space=key[1],
        source=body.plans[0].source,
        data_timestamp=body.plans[0].as_of.isoformat(),
        explanation="Lowest expected cost within shared spend and reserved peak space.",
        allocations=items,
    )
