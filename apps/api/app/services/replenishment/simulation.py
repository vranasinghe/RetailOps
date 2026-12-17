"""Daily FEFO ledger for a single item and store, with inclusive use-by dates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.services.replenishment.inputs import Path, Plan


@dataclass(frozen=True)
class Outcome:
    lost: float
    sold: float
    spoiled: float
    stock_days: float
    ending: float
    unfilled: float
    peak: float
    fill: float
    expired_batches: dict[str, float]


def simulate(p: Plan, path: Path, quantity: int) -> Outcome:
    # Each row is quantity by (last usable day, receipt sequence, lot identifier).
    stock: dict[tuple[int, int, str], float] = {}

    def expiry(d: date | None) -> int:
        return (d - p.as_of).days if d else 10**9

    for idx, b in enumerate(p.lots):
        stock[expiry(b.expires), idx, b.batch_id] = b.units
    if not p.lots and p.on_hand:
        stock[10**9, 0, "opening"] = p.on_hand
    inbound: dict[int, list[tuple[int, int, str, int]]] = {}
    for idx, order in enumerate(p.orders):
        if order.open_units:
            inbound.setdefault((order.due - p.as_of).days, []).append(
                (expiry(order.expires), idx + 50, "po/" + order.po_id, order.open_units)
            )
    if quantity:
        end = path.lead_days + p.shelf_days if p.shelf_days else 10**9
        inbound.setdefault(path.lead_days + 1, []).append((end, 100, "new", quantity))
    expired: dict[str, float] = {}
    lost = sold = days = peak = 0.0
    due = float(p.commitments)
    for day, demand in enumerate(path.demand, 1):
        for key in list(stock):
            if key[0] < day:
                expired[key[2]] = expired.get(key[2], 0) + stock.pop(key)
        for last, sequence, batch, units in inbound.get(day, []):
            stock[last, sequence, batch] = units
        available = sum(stock.values())
        peak = max(peak, available)
        committed = min(available, due)
        due -= committed
        served = min(available - committed, demand)
        sold += served
        lost += demand - served
        use = served + committed
        for key in sorted(stock):
            used = min(use, stock[key])
            use -= used
            stock[key] -= used
            if stock[key] <= 1e-9:
                del stock[key]
            if use <= 1e-9:
                break
        days += sum(stock.values())
    for key in list(stock):
        if key[0] <= len(path.demand):
            expired[key[2]] = expired.get(key[2], 0) + stock.pop(key)
    ending = sum(stock.values())
    # Reserve room for later committed receipts even though future depletion is unknown.
    peak = max(
        peak,
        ending
        + sum(po.open_units for po in p.orders if (po.due - p.as_of).days > len(path.demand)),
    )
    return Outcome(
        lost,
        sold,
        sum(expired.values()),
        days,
        ending,
        due,
        peak,
        sold / (sold + lost) if sold + lost else 1.0,
        expired,
    )
