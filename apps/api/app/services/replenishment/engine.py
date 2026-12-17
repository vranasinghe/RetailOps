"""Finite case-pack search over a shared set of daily demand and lead scenarios."""

from __future__ import annotations

import math
from statistics import NormalDist, fmean, pstdev
from typing import Any

from app.services.inventory import decide
from app.services.replenishment.classification import SERVICE
from app.services.replenishment.inputs import Path, Plan
from app.services.replenishment.simulation import simulate


class SearchError(RuntimeError):
    """Search was unable to certify a decision."""


def quantile(values: list[float], level: float) -> float:
    return sorted(values)[max(0, math.ceil(level * len(values)) - 1)]


def scenarios(p: Plan) -> list[Path]:
    return p.paths or [Path(lead_days=p.supplier.lead_days, demand=p.daily_forecast)]


def risk(p: Plan) -> dict[str, Any]:
    s = p.supplier
    service = p.service_level if p.service_level is not None else SERVICE[p.importance]
    sigma = max(pstdev(p.history) if p.history else 0.0, p.forecast_sd or 0.0)
    lead_sd = pstdev(s.lead_history) if s.lead_history else s.lead_sd or 0.0
    paths = scenarios(p)
    daily = fmean(fmean(path.demand) for path in paths)

    def protection(extra: int) -> tuple[float, float]:
        sums = [sum(path.demand[: path.lead_days + extra]) for path in paths]
        mean = fmean(sums)
        buffer = (
            quantile(sums, service) - mean
            if p.paths
            else NormalDist().inv_cdf(service)
            * math.sqrt((s.lead_days + extra) * sigma**2 + daily**2 * lead_sd**2)
        )
        return mean, max(0.0, buffer)

    lead, ss = protection(0)
    protected, review_ss = protection(p.review_days)
    return dict(
        service_level=service,
        expected_demand=daily,
        lead_time_demand=lead,
        demand_uncertainty=pstdev([v for path in paths for v in path.demand]) if p.paths else sigma,
        lead_time_sd=pstdev([path.lead_days for path in paths]) if p.paths else lead_sd,
        lead_days=fmean(path.lead_days for path in paths),
        method="empirical" if p.paths else "independent_normal",
        safety_stock=ss,
        reorder_point=lead + ss,
        review_safety_stock=review_ss,
        order_up_to=protected + review_ss + p.stock_floor,
        reliability=s.on_time / s.deliveries if s.on_time is not None and s.deliveries else None,
    )


def rounded(raw: float, p: Plan) -> int:
    if raw <= 0:
        return 0
    return math.ceil(max(raw, p.supplier.minimum) / p.supplier.pack) * p.supplier.pack


def assess(p: Plan, q: int) -> dict[str, Any]:
    """Check the exact quantity. Never round a human edit into compliance."""
    c, s = p.costs, p.supplier
    reasons = []
    if q < 0 or q % s.pack or (q and q < s.minimum) or q > s.maximum:
        reasons.append("outside supplier quantity or pack rules")
    if q and (not s.available or p.as_of.weekday() not in s.weekdays):
        reasons.append("supplier closed or unavailable")
    if q and not p.storage_compatible:
        reasons.append("incompatible storage")
    spend = q * c.unit + (c.ordering + c.freight if q else 0)
    if spend > p.budget:
        reasons.append("purchasing budget exceeded")
    paths = scenarios(p)
    if p.shelf_days:
        use = fmean(
            sum(path.demand[path.lead_days : path.lead_days + p.shelf_days]) for path in paths
        )
        if q > math.floor(use + p.commitments):
            reasons.append("quantity exceeds demand within shelf life")
    outcomes = [simulate(p, path, q) for path in paths]
    if any(x.peak * p.space_per_unit > p.capacity + 1e-8 for x in outcomes):
        reasons.append("warehouse capacity exceeded")
    if any(
        x.ending + 1e-8 < p.stock_floor or x.fill + 1e-9 < p.minimum_fill or x.unfilled > 1e-8
        for x in outcomes
    ):
        reasons.append("availability, commitments or final stock requirement unmet")
    waste = fmean(x.spoiled for x in outcomes)
    lost = fmean(x.lost for x in outcomes)
    components = dict(
        purchase=q * c.unit,
        ordering=c.ordering if q else 0,
        freight=c.freight if q else 0,
        holding=c.holding_daily * fmean(x.stock_days for x in outcomes),
        stockout=c.stockout * fmean(x.unfilled + x.lost for x in outcomes),
        lost_margin=c.lost_margin * lost,
        expiry=c.expiry * waste,
        disposal=c.disposal * waste,
    )
    cost = sum(components.values())
    if not math.isfinite(cost):
        raise SearchError("non-finite cost")
    return dict(
        quantity=q,
        feasible=not reasons,
        reasons=reasons,
        purchase_cost=q * c.unit,
        spend=spend,
        expected_cost=cost,
        costs=components,
        expected_spoilage=waste,
        expected_lost=lost,
        expected_fill=fmean(x.fill for x in outcomes),
        peak_space=max(x.peak for x in outcomes) * p.space_per_unit,
    )


def policies(
    p: Plan, r: dict[str, Any], lead_position: float, review_position: float
) -> dict[str, float | None]:
    c, s = p.costs, p.supplier
    baseline = decide(
        item_id=p.item_id,
        store_id=p.store_id,
        on_hand=p.on_hand,
        daily_demand=fmean(p.daily_forecast),
        safety_stock=p.fixed_safety,
        lead_time_days=s.lead_days,
        source=p.source,
    ).order_quantity
    gap = r["reorder_point"] + p.stock_floor - lead_position
    target = max(0.0, r["order_up_to"] - review_position)
    eoq = (
        math.sqrt(2 * r["expected_demand"] * c.ordering / c.holding_daily)
        if (c.holding_daily and c.ordering and not p.shelf_days and r["expected_demand"])
        else None
    )
    under = c.lost_margin + c.stockout
    over = c.unit + c.expiry + c.disposal
    news = None
    if p.paths and under and over:
        # Single selling period, unmet demand cannot be recovered.
        news = max(
            0.0,
            quantile([sum(x.demand[x.lead_days :]) for x in p.paths], under / (under + over))
            - max(0.0, review_position - r["lead_time_demand"]),
        )
    return dict(
        fixed=baseline,
        reorder_point=max(0.0, gap),
        order_up_to=target,
        continuous=target if gap > 0 else 0.0,
        periodic=target,
        eoq=(eoq if gap > 0 else 0.0) if eoq is not None else None,
        newsvendor=news,
    )


def search(
    p: Plan, trigger: bool, required: float, options: list[dict[str, Any]] | None = None
) -> tuple[dict[str, Any] | None, list[str], int]:
    s, c = p.supplier, p.costs
    first = rounded(max(1.0, required), p)
    cap = min(s.maximum, p.capacity // p.space_per_unit)
    if c.unit:
        cap = min(cap, (p.budget - c.ordering - c.freight) // c.unit)
    # No additional sale, floor or buffer can be served above this bound.
    useful = max(sum(x.demand) for x in scenarios(p)) + p.commitments + p.stock_floor + required
    cap = min(cap, rounded(useful, p))
    count = max(0, (cap - first) // s.pack + 1)
    work = count * len(scenarios(p)) * len(p.daily_forecast) * (1 + len(p.lots) + len(p.orders))
    zero = assess(p, 0)
    if not trigger and zero["feasible"]:
        if options is not None:
            options.append(zero)
        return zero, [], 1
    if work > 2_000_000 or count > 5000:
        raise SearchError("case-pack search exceeds the configured work limit")
    failures: set[str] = set()
    best = None
    tested = 1
    for q in range(first, max(first, cap) + 1, s.pack):
        candidate = assess(p, q)
        tested += 1
        if not candidate["feasible"]:
            failures.update(candidate["reasons"])
            continue
        if options is not None:
            options.append(candidate)
        if best is None or candidate["expected_cost"] < best["expected_cost"]:
            best = candidate
    return best, sorted(failures) if best is None else [], tested


def plan(p: Plan, *, options: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    r = risk(p)
    s = p.supplier

    def projection(window: int) -> tuple[float, int, dict[str, float]]:
        projected = simulate(p, Path(lead_days=s.lead_days, demand=p.daily_forecast[:window]), 0)
        late = sum(po.open_units for po in p.orders if (po.due - p.as_of).days > window)
        return p.position - late - projected.spoiled, late, projected.expired_batches

    lead = projection(max(1, s.lead_days))
    review = projection(s.lead_days + p.review_days)
    usable, late, expired = review if p.review == "periodic" else lead
    threshold = r["order_up_to"] if p.review == "periodic" else r["reorder_point"] + p.stock_floor
    required = max(0.0, threshold - usable)
    strategies = policies(p, r, lead[0], review[0])
    comparisons = {
        key: dict(raw_quantity=value, **assess(p, rounded(value, p))) if value is not None else None
        for key, value in strategies.items()
    }
    result = dict(
        item_id=p.item_id,
        store_id=p.store_id,
        source=p.source,
        model_version=p.model_version,
        data_timestamp=p.as_of.isoformat(),
        current_inventory=p.on_hand,
        inventory_position=p.position,
        outstanding=p.outstanding,
        committed=p.commitments,
        late_receipts=late,
        usable_position=usable,
        projected_expired_batches=expired,
        constraints=dict(
            supplier=s.model_dump(mode="json"),
            capacity=p.capacity,
            space_per_unit=p.space_per_unit,
            storage_compatible=p.storage_compatible,
            budget=p.budget,
            minimum_fill=p.minimum_fill,
            stock_floor=p.stock_floor,
            shelf_days=p.shelf_days,
            review=p.review,
            review_days=p.review_days,
            required_units=required,
        ),
        comparisons=comparisons,
        **r,
    )
    try:
        best, why, count = search(p, required > 0, required, options)
    except SearchError as exc:
        return dict(**result, status="optimization_failed", quantity=None, explanation=str(exc))
    if best is None:
        return dict(
            **result,
            status="infeasible",
            quantity=None,
            tested=count,
            explanation="No valid order. " + "; ".join(why),
            reasons=why,
        )
    explanation = (
        f"Usable position {usable:g} versus {p.review} target {threshold:.2f}. "
        f"Open orders {p.outstanding}, late receipts {late}, commitments {p.commitments}. "
        f"Target service {r['service_level']:.1%}. "
    )
    if best["quantity"]:
        explanation += (
            f"Lowest expected cost among eligible packs of {s.pack} with minimum {s.minimum}."
        )
    else:
        explanation += "Current stock and receipts cover the policy and availability rules."
    return dict(
        **result,
        **best,
        policy="constrained_cost",
        matching_policies=[
            name
            for name, v in comparisons.items()
            if v is not None and v["quantity"] == best["quantity"]
        ],
        status="recommended" if best["quantity"] else "no_order",
        tested=count,
        explanation=explanation,
    )
