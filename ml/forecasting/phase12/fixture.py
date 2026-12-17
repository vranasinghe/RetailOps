"""Deterministic invented panel, isolated from the legacy smoke benchmark."""

from pathlib import Path

import numpy as np
import pandas as pd

from ml.ingestion.catalog import IngestionReport
from ml.ingestion.pipeline import IngestRequest, ingest


def synthetic(root: Path, seed: int, *, store_groups: int = 1) -> IngestionReport:
    rng = np.random.default_rng(seed)
    raw = root / "raw" / str(seed)
    raw.mkdir(parents=True, exist_ok=True)
    days = np.arange(420)
    dates = pd.date_range("2022-01-01", periods=len(days))
    holiday = days % 47 == 0
    weekly = 11101 + days // 7
    calendar = pd.DataFrame(
        dict(
            d=[f"d_{d + 1}" for d in days],
            date=dates,
            wm_yr_wk=weekly,
            weekday=dates.day_name(),
            month=dates.month,
            year=dates.year,
            event_name_1=np.where(holiday, "FixtureDay", ""),
            event_type_1=np.where(holiday, "Synthetic", ""),
            snap_CA=(days % 13 == 0).astype(int),
            snap_TX=(days % 11 == 0).astype(int),
            snap_WI=0,
        )
    )
    sales = []
    prices = []
    if not 1 <= store_groups <= 10:
        raise ValueError("synthetic benchmark supports 1 to 10 store groups")
    stores = [
        store
        for n in range(store_groups)
        for store in (f"CA_{2 * n + 1}", f"CA_{2 * n + 2}", f"TX_{n + 1}")
    ]
    for index, store in enumerate(stores):
        j = index % 3
        for i in range(8):
            cat = ["FOODS", "HOBBIES"][i // 4]
            dept = f"{cat}_{1 + i % 2}"
            item = f"{dept}_{i + 1:03d}"
            price = np.round((2 + i * 0.5) * rng.uniform(0.85, 1.1, 60), 2)
            for k, p in enumerate(price):
                prices.append(dict(item_id=item, store_id=store, wm_yr_wk=11101 + k, sell_price=p))
            rate = (2 + i % 4 + j) * (1 + 0.35 * (dates.day_of_week >= 5) + holiday + days / 1800)
            units = rng.poisson(rate * (2 + i * 0.5) / price[days // 7])
            if i % 4 == 0:
                units = (rng.random(len(days)) < 0.16).astype(int) * 2
            if i % 4 == 1:
                units = (rng.random(len(days)) < 0.24) * rng.choice([1, 2, 14], len(days))
            sales.append(
                dict(
                    item_id=item,
                    dept_id=dept,
                    cat_id=cat,
                    store_id=store,
                    state_id=store[:2],
                    **dict(zip(calendar.d, units, strict=True)),
                )
            )
    for name, frame in [
        ("calendar", calendar),
        ("sales", pd.DataFrame(sales)),
        ("prices", pd.DataFrame(prices)),
    ]:
        frame.to_csv(raw / f"{name}.csv", index=False)
    return ingest(
        IngestRequest(
            data_root=root,
            profile="full",
            sales=raw / "sales.csv",
            prices=raw / "prices.csv",
            calendar=raw / "calendar.csv",
            source="synthetic:phase12",
            license_note="Invented multi-store test series. No actual retail observations.",
        )
    )
