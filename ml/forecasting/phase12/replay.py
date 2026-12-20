"""Recreate a frozen offline forecast from trusted local artifacts, without target sales."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import pandas as pd
import xgboost as xgb

from ml.forecasting.phase12.design import COLUMNS, SCHEMA, design
from ml.forecasting.phase12.models import BASE, predict, route
from ml.forecasting.phase12.scores import intervals
from ml.ingestion.paths import sha256_file


def verify(bundle: Path) -> None:
    expected = json.loads((bundle / "checksums.json").read_text(encoding="utf-8"))
    actual = {
        p.relative_to(bundle).as_posix(): sha256_file(p)
        for p in bundle.rglob("*")
        if p.is_file() and p != bundle / "checksums.json"
    }
    if expected != actual:
        raise ValueError("bundle checksum mismatch")


def forecast(bundle: Path, history: pd.DataFrame, known_calendar: pd.DataFrame) -> pd.DataFrame:
    """Use a trusted benchmark bundle with its original panel. No live alias changes."""
    verify(bundle)

    def read(name: str) -> Any:
        return json.loads((bundle / name).read_text(encoding="utf-8"))

    meta = read("provenance.json")
    if meta["schema"] != SCHEMA or meta["features"] != COLUMNS:
        raise ValueError("incompatible feature schema")
    policy = read("decision.json")["policy"]
    final = [r for r in read("runs.json") if r["stage"] == "final"]
    origin = pd.Timestamp(final[0]["origin"])
    if history.date.max() != origin or any(r["origin"] != final[0]["origin"] for r in final):
        raise ValueError("expected the frozen training cutoff")
    future = known_calendar.loc[
        known_calendar.date > origin, ["date", "state_id", "event_name_1", "event_type_1", "snap"]
    ].drop_duplicates()
    if future.duplicated(["state_id", "date"]).any():
        raise ValueError("ambiguous future calendar")
    panel = pd.concat([history, future], ignore_index=True)
    fold = design(panel, origin, list(range(1, 29)), inference=True)
    predictions = []
    for record in final:
        name = record["model"]
        path = f"final-{record['origin']}-{name}"
        recipe = read(f"{path}/recipe.json")
        if recipe["category_codes"] != fold.codes.maps:
            raise ValueError("category mapping changed")
        model: Any = None
        if name == "xgboost":
            model = xgb.XGBRegressor(n_jobs=1)
            model.load_model(str(bundle / path / "tree.json"))
        elif name not in BASE:
            model = lgb.Booster(model_file=str(bundle / path / "tree.txt"))
        predictions.append(predict(name, fold, {}, fitted=model)[0])
    rows = route(pd.concat(predictions, ignore_index=True), policy).drop(columns="target")
    return intervals(pd.read_parquet(bundle / "calibration.parquet"), rows)[0]
