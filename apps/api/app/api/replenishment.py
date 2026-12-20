"""Reviewable plans. A decision never submits a purchase order."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import select, update

from app.api.deps import Db, require_roles
from app.db.tables import RecommendationRow, UserRow
from app.services.identity import audit, now_text
from app.services.replenishment.classification import Assortment, classify
from app.services.replenishment.engine import assess, plan
from app.services.replenishment.inputs import Input, Plan, Positive
from app.services.replenishment.portfolio import Portfolio, allocate

router = APIRouter(prefix="/api/v1/replenishment", tags=["Replenishment"])
Operator = Annotated[UserRow, Depends(require_roles("administrator", "ml_engineer"))]
Admin = Annotated[UserRow, Depends(require_roles("administrator"))]
Reader = Annotated[
    UserRow, Depends(require_roles("administrator", "ml_engineer", "business_analyst"))
]


class Review(Input):
    revision: Positive
    action: Literal["approve", "reject", "modify", "expire"]
    quantity: Positive | None = None
    note: str = Field(min_length=1, max_length=500)


def display(row: RecommendationRow) -> dict[str, Any]:
    stale = row.state in ("pending", "modified") and datetime.fromisoformat(
        row.expires_at
    ) <= datetime.now(UTC)
    return dict(
        id=row.id,
        revision=row.revision,
        state="expired" if stale else row.state,
        expires_at=row.expires_at,
        created_at=row.created_at,
        decision=json.loads(row.decision),
        changes=json.loads(row.changes),
        snapshot=json.loads(row.snapshot),
    )


@router.post("/classify")
def assortment(body: Assortment, user: Reader) -> list[dict[str, Any]]:
    """Classify demand and importance from submitted histories."""
    return classify(body)


@router.post("/allocate")
def allocation(body: Portfolio, user: Operator) -> dict[str, Any]:
    """Allocate competing requests under shared constraints."""
    return allocate(body)


@router.post("/preview")
def preview(body: Plan, user: Operator) -> dict[str, Any]:
    """Evaluate a plan without persisting a recommendation."""
    return plan(body)


@router.post("/recommendations", status_code=201)
def create(body: Plan, user: Operator, db: Db, request: Request) -> dict[str, Any]:
    """Store a plan snapshot and proposed decision for human review."""
    decision = plan(body)
    if decision["status"] != "recommended":
        raise HTTPException(409, decision["explanation"])
    stamp = now_text()
    change = dict(actor=user.username, state="pending", at=stamp, quantity=decision["quantity"])
    row = RecommendationRow(
        id=uuid4().hex,
        revision=1,
        state="pending",
        snapshot=body.model_dump_json(),
        decision=json.dumps(decision, allow_nan=False),
        changes=json.dumps([change]),
        created_at=stamp,
        expires_at=(datetime.fromisoformat(stamp) + timedelta(hours=body.ttl_hours)).isoformat(),
    )
    db.add(row)
    audit(
        db,
        actor=user.username,
        action="propose_inventory",
        target=row.id,
        request_id=request.state.request_id,
        outcome="pending",
    )
    db.commit()
    return display(row)


@router.get("/recommendations")
def recent(
    user: Reader, db: Db, limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0)
) -> list[dict[str, Any]]:
    """List recent replenishment recommendations."""
    rows = db.scalars(
        select(RecommendationRow)
        .order_by(RecommendationRow.created_at.desc(), RecommendationRow.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [display(row) for row in rows]


@router.get("/recommendations/{key}")
def get(key: str, user: Reader, db: Db) -> dict[str, Any]:
    """Read one recommendation by identifier."""
    row = db.get(RecommendationRow, key)
    if not row:
        raise HTTPException(404, "Unknown recommendation")
    return display(row)


@router.post("/recommendations/{key}/review")
def review(key: str, body: Review, user: Admin, db: Db, request: Request) -> dict[str, Any]:
    """Apply a revision-checked review without placing a purchase order."""
    row = db.get(RecommendationRow, key)
    if not row:
        raise HTTPException(404, "Unknown recommendation")
    if row.revision != body.revision or row.state not in ("pending", "modified"):
        raise HTTPException(409, "Already decided or changed. Refresh the recommendation.")
    if (body.action == "modify") != (body.quantity is not None):
        raise HTTPException(422, "Supply a quantity only when modifying an order.")
    stamp = now_text()
    expired = datetime.fromisoformat(row.expires_at) <= datetime.fromisoformat(stamp)
    state = (
        "expired"
        if expired
        else {
            "approve": "approved",
            "reject": "rejected",
            "modify": "modified",
            "expire": "expired",
        }[body.action]
    )
    decision = json.loads(row.decision)
    changes = json.loads(row.changes)
    if state in ("modified", "approved"):
        snapshot = Plan.model_validate_json(row.snapshot)
        quantity = body.quantity if body.quantity is not None else decision["quantity"]
        evaluated = assess(snapshot, quantity)
        if not evaluated["feasible"] or quantity < decision["constraints"]["required_units"] - 1e-8:
            raise HTTPException(422, "Quantity violates pack, protection or operating constraints.")
        decision.update(evaluated)
        if state == "modified":
            decision["policy"] = "manual"
            decision["matching_policies"] = []
            decision["explanation"] = (
                f"Manual quantity {quantity}. Constraints checked. {body.note}"
            )
    changes.append(
        dict(
            actor=user.username,
            state=state,
            at=stamp,
            quantity=decision["quantity"],
            note=body.note if not expired else "Review window elapsed",
        )
    )
    statement = (
        update(RecommendationRow)
        .where(
            RecommendationRow.id == key,
            RecommendationRow.revision == body.revision,
            RecommendationRow.state.in_(["pending", "modified"]),
        )
        .values(
            state=state,
            revision=body.revision + 1,
            decision=json.dumps(decision, allow_nan=False),
            changes=json.dumps(changes),
        )
        .returning(RecommendationRow.id)
    )
    if db.scalar(statement) is None:
        raise HTTPException(409, "Recommendation changed during review.")
    audit(
        db,
        actor=user.username,
        action="review_inventory",
        target=key,
        request_id=request.state.request_id,
        outcome=state,
    )
    db.commit()
    db.refresh(row)
    if expired and body.action != "expire":
        raise HTTPException(409, "Recommendation expired. Create a fresh plan.")
    return display(row)
