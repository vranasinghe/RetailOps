"""Paired, synthetic inventory replay. Run with PYTHONPATH=apps/api."""

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta
from statistics import fmean, pstdev
from typing import Any

import numpy as np
from lightgbm import LGBMRegressor

from app.services.inventory import decide
from app.services.replenishment.engine import assess
from app.services.replenishment.inputs import Plan


@dataclass(frozen=True)
class Terms:
    opening: int = 32
    lead: int = 3
    delay: int = 3
    late: float = 0.25
    review: int = 4
    budget: int = 16000
    capacity: int = 120
    life: int = 100
    unit: int = 100
    fixed: int = 300
    holding: int = 4
    shortage: int = 350
    expiry: int = 35


BASE = Terms()
SCENARIOS = {
    "Normal": BASE,
    "Demand surge": BASE,
    "Seasonal peak": BASE,
    "Supplier delays": replace(BASE, late=0.75),
    "Budget limit": replace(BASE, budget=2700),
    "Capacity limit": replace(BASE, capacity=44),
    "Intermittent": BASE,
    "New product": replace(BASE, opening=0),
    "High holding": replace(BASE, holding=70),
    "High shortage": replace(BASE, shortage=1200),
    "Perishable": replace(BASE, life=4),
}
POLICIES = [
    "Deterministic",
    "Moving average",
    "Seasonal naive",
    "LightGBM",
    "Probabilistic",
    "Cost optimized",
    "Fixed buffer",
    "No delay allowance",
    "Ignore open orders",
]


def ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def improvement(a: float, b: float) -> float | None:
    return ratio(100 * (a - b), a)


def features(h: list[int], t: int) -> list[float]:
    return [t % 7, h[-7], fmean(h[-14:])]


def fit(h: list[int]) -> Any:
    if len(h) < 28:
        return None
    return (
        LGBMRegressor(
            n_estimators=24,
            num_leaves=6,
            min_child_samples=5,
            random_state=18,
            n_jobs=1,
            verbosity=-1,
        )
        .fit([features(h[:i], i) for i in range(14, len(h))], h[14:])
        .booster_
    )


def forecast(h: list[int], model: Any, n: int) -> list[float]:
    if model is None:
        return [fmean(h[-14:]) if h else 8.0] * n
    values = np.maximum(
        0,
        model.predict(
            np.array([[(len(h) + j) % 7, h[-7 + j % 7], fmean(h[-14:])] for j in range(n)]),
            num_threads=1,
        ),
    )
    return [float(x) for x in values]


def order(
    policy: str,
    p: Terms,
    t: int,
    h: list[int],
    pred: list[float],
    lots: dict[int, int],
    pending: list[int],
    limit: int,
) -> int:
    stock = sum(lots.values())
    position = stock + sum(pending)
    avg = fmean(h[-14:]) if h else 8.0
    span = p.lead + p.review
    if policy == "Deterministic":
        raw = (
            decide(
                item_id="a",
                store_id="s",
                on_hand=stock,
                lead_time_days=p.lead,
                safety_stock=5,
                source="simulated",
                daily_demand=avg,
            ).order_quantity
            or 0
        )
    elif policy == "Moving average":
        raw = avg * span + 5 - position
    elif policy == "Seasonal naive":
        raw = sum(h[-7 + i % 7] if len(h) >= 7 else avg for i in range(span)) + 5 - position
    else:
        sigma = pstdev(h[-28:]) if h else 3.0
        extra = p.delay * p.late
        safety = 1.28 * math.sqrt(
            (span + extra) * sigma**2 + avg**2 * p.delay**2 * p.late * (1 - p.late)
        )
        target = sum(pred[:span]) + extra * avg
        if policy == "Cost optimized":
            if limit < 4:
                return 0
            today = date(2025, 1, 1) + timedelta(days=t)

            def day(i: int) -> date:
                return today + timedelta(days=i)

            paths = [
                dict(
                    lead_days=p.lead + (p.delay if i < round(4 * p.late) else 0),
                    demand=[max(0, v + shift * sigma / math.sqrt(span)) for v in pred],
                )
                for i in range(4)
                for shift in (-1, 1)
            ]
            plan = Plan.model_validate(
                dict(
                    item_id="a",
                    store_id="s",
                    source="simulated",
                    model_version="fixed-origin",
                    as_of=today,
                    on_hand=stock,
                    lots=[
                        dict(batch_id=str(end), units=q, expires=day(end - t))
                        for end, q in lots.items()
                    ],
                    orders=[
                        dict(po_id=str(i), ordered=q, due=day(1), expires=day(p.life))
                        for i, q in enumerate(pending)
                    ],
                    supplier=dict(
                        supplier_id="sim", lead_days=p.lead, available=True, maximum=limit, pack=4
                    ),
                    costs=dict(
                        unit=p.unit,
                        ordering=p.fixed,
                        holding_daily=p.holding,
                        stockout=p.shortage,
                        expiry=p.expiry,
                    ),
                    shelf_days=p.life,
                    review_days=p.review,
                    capacity=p.capacity,
                    budget=p.budget,
                    daily_forecast=pred,
                    paths=paths,
                )
            )
            options = (assess(plan, q) for q in range(0, limit + 1, 4))
            return int(
                min((o for o in options if o["feasible"]), key=lambda o: o["expected_cost"])[
                    "quantity"
                ]
            )
        if policy == "LightGBM":
            raw = sum(pred[:span]) + 5 - position
        elif policy == "Fixed buffer":
            raw = target + 5 - position
        elif policy == "No delay allowance":
            raw = sum(pred[:span]) + 1.28 * sigma * math.sqrt(span) - position
        else:
            raw = target + safety - (stock if policy == "Ignore open orders" else position)
    return min(limit, max(0, math.ceil(raw / 4) * 4))


def replay(
    policy: str, p: Terms, history: list[int], demand: list[int], delays: list[int], model: Any
) -> dict[str, Any]:
    if (
        policy not in POLICIES
        or not demand
        or len(demand) != len(delays)
        or min(demand + history + delays) < 0
        or not 0 <= p.opening <= p.capacity
        or not 0 <= p.late <= 1
        or min(p.fixed, p.delay, p.holding, p.shortage, p.expiry, p.budget) < 0
        or min(p.review, p.life, p.unit, p.lead) < 1
    ):
        raise ValueError("invalid replay")
    h = history.copy()
    lots = {p.life: p.opening} if p.opening else {}
    pending: list[tuple[int, int]] = []
    orders = []
    lost = expired = events = days = stockdays = excess = cycles = 0
    previous = False
    for t in range(len(demand)):
        for arrival, q in pending:
            if arrival == t:
                lots[t + p.life] = lots.get(t + p.life, 0) + q
        pending = [r for r in pending if r[0] > t]
        if t % p.review == 0:
            failed = False
            room = p.capacity - sum(lots.values()) - sum(q for _, q in pending)
            limit = max(0, min(room, (p.budget - p.fixed) // p.unit) // 4 * 4)
            pred = forecast(h, model, p.lead + p.delay + p.review) if policy in POLICIES[3:] else []
            q = order(policy, p, t, h, pred, lots, [size for _, size in pending], limit)
            orders.append(q)
            if q:
                pending.append((t + p.lead + delays[t], q))
        need = demand[t]
        h.append(need)
        for expiry in sorted(lots):
            used = min(need, lots[expiry])
            need -= used
            lots[expiry] -= used
            if not lots[expiry]:
                del lots[expiry]
        expired += lots.pop(t + 1, 0)
        lost += need
        days += int(need > 0)
        events += int(need > 0 and not previous)
        previous = need > 0
        cycles += int(previous and not failed)
        failed = failed or previous
        stockdays += sum(lots.values())
        excess += max(0, sum(lots.values()) - 32)
    ending = sum(lots.values()) + sum(q for _, q in pending)
    sold = sum(demand) - lost
    assert sold + expired + ending == p.opening + sum(orders)
    costs = dict(
        holding=stockdays * p.holding,
        ordering=sum(q > 0 for q in orders) * p.fixed,
        stockout=lost * p.shortage,
        expiration=expired * p.expiry,
        purchase=sum(orders) * p.unit,
    )
    return dict(
        events=events,
        days=days,
        lost=lost,
        fill=ratio(sold, sum(demand)),
        service=1 - cycles / len(orders),
        inventory=stockdays / len(demand),
        turnover=ratio(sold * len(demand), stockdays),
        excess=excess / len(demand),
        expired=expired,
        ending=ending,
        orders=orders,
        cost=sum(costs.values()) - ending * p.unit + p.opening * p.unit,
        **costs,
    )
