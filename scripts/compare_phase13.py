"""One-cycle simulated policy comparison from a verified synthetic Phase 12 bundle."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any

import pandas as pd
from ml.forecasting.phase12.replay import verify

from app.services.replenishment.engine import assess, plan
from app.services.replenishment.inputs import Path as Scenario
from app.services.replenishment.inputs import Plan


def compare(bundle: Path) -> list[dict[str, Any]]:
    verify(bundle)
    meta = json.loads((bundle / "provenance.json").read_text(encoding="utf-8"))
    if meta["source"] != "synthetic:phase12":
        raise ValueError("synthetic fixture required")
    forecasts = pd.read_parquet(bundle / "holdout.parquet")
    previous = pd.read_parquet(bundle / "calibration.parquet")
    results = []
    for (item, store), raw in forecasts.groupby(["item_id", "store_id"]):
        g = raw.sort_values("horizon")
        if list(g.horizon) != list(range(1, 29)):
            raise ValueError("expected 28 consecutive predictions")
        calibration = previous[(previous.item_id == item) & (previous.store_id == store)]
        if calibration.target_date.max() > g.origin_date.min():
            raise ValueError("future errors cannot inform safety stock")
        recent = calibration.target.to_list()
        p = Plan.model_validate(
            dict(
                item_id=item,
                store_id=store,
                source="simulated",
                as_of=g.origin_date.iloc[0].date(),
                model_version=meta["commit"][:12] + "/" + g.component.iloc[0],
                on_hand=round(fmean(recent) * 4),
                fixed_safety=5,
                daily_forecast=g.prediction.to_list(),
                history=recent,
                forecast_sd=pstdev(calibration.target - calibration.prediction),
                supplier=dict(
                    supplier_id="scenario",
                    lead_days=3,
                    lead_sd=1,
                    available=True,
                    minimum=6,
                    pack=3,
                    maximum=600,
                ),
                review_days=25,
                budget=100000,
                capacity=700,
                costs=dict(unit=100, ordering=500, freight=100, holding_daily=1, lost_margin=250),
            )
        )
        decision = plan(p)
        # The realized sales path is introduced only after fixing all quantities.
        realized = p.model_copy(update={"paths": [Scenario(lead_days=3, demand=g.target.tolist())]})
        for name, option in {**decision["comparisons"], "constrained": decision}.items():
            if option is None or option["quantity"] is None:
                continue
            actual = assess(realized, option["quantity"])
            results.append(
                dict(
                    source=p.source,
                    item_id=item,
                    store_id=store,
                    policy=name,
                    model_version=p.model_version,
                    quantity=option["quantity"],
                    feasible=actual["feasible"],
                    cost_minor=actual["expected_cost"],
                    lost=actual["expected_lost"],
                    spoilage=actual["expected_spoilage"],
                    fill=actual["expected_fill"],
                )
            )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = compare(args.bundle)
    with args.output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(
        pd.DataFrame(rows)
        .groupby("policy")
        .agg(
            series=("item_id", "size"),
            feasible=("feasible", "sum"),
            cost=("cost_minor", "sum"),
            lost=("lost", "sum"),
            mean_fill=("fill", "mean"),
        )
    )
