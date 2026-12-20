"""Rebuild the synthetic replay and public schema from source."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from ml.forecasting.phase12.fixture import synthetic

from app.main import create_app


def replay(units: list[int]) -> dict[str, object]:
    if len(units) != 420:
        raise ValueError("expected 420 daily observations")
    prefix = units[:-28]
    forecast = prefix[-7:] * 4
    errors = [
        [abs(prefix[t + j] - prefix[t - 7 + j % 7]) for t in range(112, 392, 28)] for j in range(28)
    ]
    return dict(
        history=prefix[-28:],
        point=forecast,
        radius=[sorted(e)[8] for e in errors],
        actual=units[-28:],
    )


def fixture() -> dict[str, object]:
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthetic(root, 19)
        frame = pd.read_csv(root / "raw/19/sales.csv")
        return {
            item: {
                store: replay(group.filter(regex=r"^d_").iloc[0].astype(int).tolist())
                for store, group in items.groupby("store_id")
            }
            for item, items in frame.groupby("item_id")
        }


if __name__ == "__main__":
    for dest, data in [
        ("apps/web/src/lib/replay.json", fixture()),
        ("docs/api/openapi.json", create_app().openapi()),
    ]:
        Path(dest).write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf8")
