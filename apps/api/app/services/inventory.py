"""Reorder suggestions. Missing inputs are insufficient data, not a guessed order."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InventoryDecision:
    item_id: str
    store_id: str
    source: str
    status: str
    order_quantity: float | None
    reason: str


def decide(
    *,
    item_id: str,
    store_id: str,
    on_hand: float | None,
    lead_time_days: int | None,
    safety_stock: float | None,
    source: str,
    daily_demand: float | None,
) -> InventoryDecision:
    """Cover daily demand over the lead time plus safety stock, when every input exists.

    Each forecast row predicts one day's units, so `daily_demand` is a per-day rate.
    """
    if on_hand is None or lead_time_days is None or safety_stock is None or daily_demand is None:
        return InventoryDecision(
            item_id=item_id,
            store_id=store_id,
            source=source,
            status="insufficient_data",
            order_quantity=None,
            reason="on-hand, lead time, safety stock, and a forecast are required",
        )
    cover = daily_demand * lead_time_days + safety_stock
    quantity = max(0.0, cover - on_hand)
    return InventoryDecision(
        item_id=item_id,
        store_id=store_id,
        source=source,
        status="ok",
        order_quantity=quantity,
        reason="heuristic cover of lead-time demand plus safety stock; not an optimized policy",
    )
