"""Hand examples for daily unit flows, policy costs, constraints and approval boundaries."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import NormalDist
from typing import Any, cast

import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import select
from tests.test_phase06 import _app, _login

from app.db.tables import AuditEventRow, RecommendationRow
from app.services.replenishment.classification import Assortment, classify
from app.services.replenishment.engine import assess, plan, risk, scenarios
from app.services.replenishment.inputs import Plan
from app.services.replenishment.simulation import simulate


def example(**updates: Any) -> Plan:
    supplier = dict(supplier_id="fixture", lead_days=2, maximum=100, available=True)
    supplier.update(updates.pop("supplier", {}))
    data = dict(
        item_id="Item",
        store_id="Shop",
        source="simulated",
        as_of="2026-01-05",
        model_version="fixture",
        on_hand=4,
        supplier=supplier,
        review_days=2,
        budget=10000,
        capacity=200,
        forecast_sd=0,
        costs={"unit": 10},
        daily_forecast=[3, 3, 3, 3],
    )
    return Plan.model_validate({**data, **updates})


def test_manual_reconciliation() -> None:
    p = example(
        on_hand=8,
        backorders=3,
        reserved=2,
        reserved_in_backorders=1,
        orders=[dict(po_id="P1", ordered=8, received=3, due="2026-01-07")],
    )
    d = plan(p)
    assert d["inventory_position"] == 8 + 5 - 4
    assert d["quantity"] == 3 and d["purchase_cost"] == 30
    assert d["reorder_point"] == 6 and d["order_up_to"] == 12
    assert d["comparisons"]["fixed"]["raw_quantity"] == 0
    assert d["reliability"] is None
    assert d["source"] == "simulated" and d["model_version"] == "fixture"


def test_late_receipt_and_duplicate() -> None:
    order = dict(po_id="P1", ordered=15, due="2026-01-20")
    d = plan(example(orders=[order]))
    assert d["inventory_position"] == 19 and d["usable_position"] == 4
    assert d["quantity"] == 8 and d["late_receipts"] == 15
    with pytest.raises(ValidationError):
        example(orders=[order, order])
    with pytest.raises(ValidationError):
        example(orders=[{**order, "received": 16}])
    with pytest.raises(ValidationError):
        example(orders=[{**order, "due": "2026-01-05"}])


def test_policy_comparison_uses_each_receipt_window() -> None:
    orders = [dict(po_id="P1", ordered=5, due="2026-01-08")]
    for review in ("continuous", "periodic"):
        comparisons = plan(example(orders=orders, review=review))["comparisons"]
        assert comparisons["reorder_point"]["quantity"] == 2
        assert comparisons["periodic"]["quantity"] == 3
        assert comparisons["continuous"]["quantity"] == 3


def test_closed_form_uncertainty() -> None:
    p = example(
        history=[1, 5],
        forecast_sd=1,
        service_level=0.95,
        supplier={"lead_history": [1, 3], "deliveries": 20, "on_time": 17},
    )
    r = risk(p)
    assert r["safety_stock"] == pytest.approx(NormalDist().inv_cdf(0.95) * (2 * 4 + 9) ** 0.5)
    assert r["reliability"] == 0.85
    assert plan(p)["quantity"] > plan(example())["quantity"]
    assert (
        risk(example(importance="A", forecast_sd=1))["safety_stock"]
        > risk(example(importance="C", forecast_sd=1))["safety_stock"]
    )


def test_empirical_delays_and_newsvendor() -> None:
    p = example(
        daily_forecast=[3] * 5,
        paths=[{"lead_days": 1, "demand": [1] * 5}, {"lead_days": 3, "demand": [4] * 5}],
        costs=dict(unit=10, lost_margin=20),
    )
    result = plan(p)
    assert result["method"] == "empirical"
    assert result["lead_time_demand"] == 6.5 and result["safety_stock"] == 5.5
    assert result["order_up_to"] == 20
    assert result["comparisons"]["newsvendor"]["raw_quantity"] == 8
    assert result["quantity"] == 16


@pytest.mark.parametrize(
    "kwargs",
    [
        {"on_hand": -1},
        {"reserved": 5},
        {"forecast_sd": float("nan")},
        {"daily_forecast": [4]},
        {"daily_forecast": [1, -1, 1, 1]},
        {"reserved_in_backorders": 1},
        {"supplier": {"pack": 0}},
        {"supplier": {"on_time": 2, "deliveries": 1}},
        {"on_hand": 2.5},
        {"lots": [{"batch_id": "a", "units": 1, "expires": "2026-01-10"}]},
    ],
)
def test_invalid(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        example(**kwargs)


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"budget": 0}, "budget"),
        ({"capacity": 0}, "capacity"),
        ({"storage_compatible": False}, "storage"),
        ({"supplier": {"weekdays": [1, 2]}}, "closed"),
        ({"supplier": {"available": False}}, "unavailable"),
        ({"supplier": {"minimum": 9, "maximum": 8}}, "supplier"),
        ({"supplier": {"minimum": 8, "pack": 6}, "budget": 85}, "budget"),
        ({"minimum_fill": 1}, "availability"),
        ({"space_per_unit": 20, "capacity": 100}, "capacity"),
    ],
)
def test_infeasible(kwargs: dict[str, Any], reason: str) -> None:
    result = plan(example(**kwargs))
    assert result["status"] == "infeasible" and result["quantity"] is None
    assert reason in result["explanation"]


def test_zero_and_trigger() -> None:
    assert plan(example(on_hand=0, daily_forecast=[0] * 4))["status"] == "no_order"
    assert plan(example(on_hand=0))["quantity"] == 12
    assert plan(example(on_hand=6, review="continuous"))["quantity"] == 0
    assert plan(example(on_hand=6, review="periodic"))["quantity"] == 6
    assert plan(example(supplier={"minimum": 13, "pack": 6}))["quantity"] == 18


def test_fefo_and_shelf_limit() -> None:
    lots = [
        dict(batch_id="long", units=2, expires="2026-01-20"),
        dict(batch_id="short", units=4, expires="2026-01-06"),
    ]
    p = example(on_hand=6, lots=lots, shelf_days=2, costs=dict(unit=10, expiry=5, disposal=2))
    result = simulate(p, scenarios(p)[0], 0)
    assert result.expired_batches == {"short": 1}
    assert result.sold == 5 and result.lost == 7
    assert assess(p, 6)["costs"]["expiry"] == 5
    assert assess(p, 6)["costs"]["disposal"] == 2
    assert not assess(p, 7)["feasible"]
    assert plan(p)["status"] == "infeasible"


def test_independent_cost_enumeration() -> None:
    # No starting stock, immediate receipt. With demand 2,2,3,3 and a two-day
    # policy floor, 4..12 units are legal. Compare against a separate ledger.
    p = example(
        on_hand=0,
        supplier=dict(lead_days=0, maximum=12),
        daily_forecast=[2, 2, 3, 3],
        costs=dict(unit=10, ordering=8, freight=2, holding_daily=1, stockout=5, lost_margin=40),
    )
    costs = {
        q: 10 * q + 10 + sum(max(0, q - used) for used in [2, 4, 7, 10]) + 45 * max(0, 10 - q)
        for q in range(4, 13)
    }
    result = plan(p)
    assert result["quantity"] == min(costs, key=lambda q: costs[q]) == 10
    assert result["expected_cost"] == min(costs.values())
    assert result["spend"] == 110
    assert not assess(p, 13)["feasible"]


def test_bounded_search_fails_closed() -> None:
    p = example(
        supplier=dict(maximum=100000), capacity=100000, budget=1000000, daily_forecast=[5000] * 4
    )
    result = plan(p)
    assert result["status"] == "optimization_failed" and result["quantity"] is None


def test_classification() -> None:
    body = Assortment.model_validate(
        dict(
            store_id="s",
            series=[
                dict(item_id="a", unit_cost=90, history=[1, 1, 1, 1]),
                dict(item_id="b", unit_cost=9, history=[0, 0, 0, 4]),
                dict(item_id="c", unit_cost=1, history=[0, 0, 0, 0]),
            ],
        )
    )
    a, b, c = classify(body)
    assert [a["classification"], b["classification"], c["classification"]] == ["AX", "BZ", "CZ"]
    assert a["annual_value"] == 90 * 365 and b["adi"] == 4
    assert a["service_level"] > c["service_level"] and c["cv"] is None
    assert classify(body.model_copy(update={"a": 0.94}))[1]["classification"] == "AZ"


URL = "/api/v1/replenishment/recommendations"


def test_review_and_roles(tmp_path: Path) -> None:
    client = _app(tmp_path)
    body = example(supplier={"pack": 2}).model_dump(mode="json")
    token = _login(client, "vic", "viewer-pass-ok")
    assert client.post(URL, json=body, headers={"x-csrf-token": token}).status_code == 403
    token = _login(client, "mia", "engineer-pass-ok")
    headers = {"x-csrf-token": token}
    assert client.post(URL, json=body).status_code == 403
    created = client.post(URL, json=body, headers=headers)
    assert created.status_code == 201, created.text
    row = created.json()
    assert row["state"] == "pending"
    path = f"{URL}/{row['id']}/review"
    change = dict(action="modify", revision=1, note="Case planning", quantity=9)
    assert client.post(path, json=change, headers=headers).status_code == 403
    headers = {"x-csrf-token": _login(client, "ada", "administrator-pass")}
    assert client.post(path, json=change, headers=headers).status_code == 422
    change["quantity"] = 10
    modified = client.post(path, json=change, headers=headers).json()
    assert modified["state"] == "modified" and modified["decision"]["purchase_cost"] == 100
    assert client.post(path, json=change, headers=headers).status_code == 409
    approve = dict(action="approve", revision=2, note="Checked")
    approved = client.post(path, json=approve, headers=headers).json()
    assert approved["state"] == "approved" and len(approved["changes"]) == 3
    assert client.post(path, json=approve, headers=headers).status_code == 409
    assert client.get(URL).json()[0]["revision"] == 3
    with cast(FastAPI, client.app).state.sessions() as db:
        actions = db.scalars(select(AuditEventRow).where(AuditEventRow.target == row["id"])).all()
        assert {a.outcome for a in actions} == {"pending", "modified", "approved"}


def test_reject_and_expire(tmp_path: Path) -> None:
    client = _app(tmp_path)
    headers = {"x-csrf-token": _login(client, "ada", "administrator-pass")}
    for action in ["reject", "expire", "timeout"]:
        row = client.post(URL, json=example().model_dump(mode="json"), headers=headers).json()
        url = f"{URL}/{row['id']}"
        if action == "timeout":
            with cast(FastAPI, client.app).state.sessions() as db:
                record = db.get(RecommendationRow, row["id"])
                record.expires_at = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
                db.commit()
            assert client.get(url).json()["state"] == "expired"
        response = client.post(
            url + "/review",
            headers=headers,
            json=dict(action="approve" if action == "timeout" else action, revision=1, note="test"),
        )
        assert response.status_code == (409 if action == "timeout" else 200)
        assert client.get(url).json()["state"] == ("rejected" if action == "reject" else "expired")


def test_shared_budget_allocation() -> None:
    from app.services.replenishment.portfolio import Portfolio, allocate

    def line(item: str, margin: int) -> Plan:
        return example(
            item_id=item,
            on_hand=0,
            daily_forecast=[2, 2, 2, 2],
            supplier=dict(lead_days=0),
            costs=dict(unit=10, lost_margin=margin),
        )

    body = Portfolio(plans=[line("low", 20), line("high", 80)], budget=120, capacity=100)
    selected = allocate(body)
    assert selected["spend"] == 120
    assert [entry["quantity"] for entry in selected["allocations"]] == [4, 8]
    assert allocate(body.model_copy(update={"capacity": 7}))["status"] == "infeasible"
    with pytest.raises(ValidationError):
        Portfolio(plans=[line("low", 20), line("low", 80)], budget=120, capacity=100)


def test_migration_and_rollback(tmp_path: Path) -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    from alembic import command

    url = "sqlite:///" + (tmp_path / "migration.sqlite").as_posix()
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    assert inspect(engine).has_table("inventory_recommendations")
    command.downgrade(cfg, "0003")
    assert not inspect(engine).has_table("inventory_recommendations")
    command.upgrade(cfg, "head")
    assert inspect(engine).has_table("inventory_recommendations")
    engine.dispose()


def test_cross_channel_and_eoq() -> None:
    p = example(
        supplier={"lead_days": 2, "pack": 2}, costs=dict(unit=15, ordering=100, holding_daily=2)
    )
    result = plan(p)
    assert result["comparisons"]["eoq"]["raw_quantity"] == pytest.approx(300**0.5)
    assert result["comparisons"]["eoq"]["quantity"] == 18
    assert result["comparisons"]["newsvendor"] is None
    assert not assess(p, 9)["feasible"]


def test_policies_api(tmp_path: Path) -> None:
    client = _app(tmp_path)
    headers = {"x-csrf-token": _login(client, "mia", "engineer-pass-ok")}
    base = "/api/v1/replenishment"
    body = example().model_dump(mode="json")
    assert client.post(base + "/preview", json=body, headers=headers).json()["quantity"] == 8
    assert client.post(URL, json={**body, "budget": 0}, headers=headers).status_code == 409
    assert (
        client.post(
            base + "/allocate",
            json={"plans": [body], "budget": 0, "capacity": 100},
            headers=headers,
        ).json()["status"]
        == "infeasible"
    )
    abc = client.post(
        base + "/classify",
        headers=headers,
        json=dict(store_id="shop", series=[dict(item_id="i", unit_cost=10, history=[1, 1])]),
    )
    assert abc.json()[0]["classification"] == "AX"
