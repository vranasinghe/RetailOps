"""Check trusted local synthetic run files, MLflow IDs and inference without holdout labels."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from ml.forecasting.cli import resolve_report
from ml.forecasting.phase12.replay import forecast, verify
from ml.forecasting.phase12.scores import point
from ml.training_gate import load_training_frame

ROOT = Path(__file__).resolve().parents[1]


def check(bundle: Path, search: Path) -> None:
    root = ROOT / "data/mlflow/phase12"
    verify(bundle)
    meta = json.loads((bundle / "provenance.json").read_text(encoding="utf-8"))
    if meta["source"] != "synthetic:phase12":
        raise ValueError("only the synthetic benchmark is supported")
    report = resolve_report(root / "fixture", meta["dataset_version"], meta["source"])
    history = load_training_frame(root / "fixture", report)
    history.date = pd.to_datetime(history.date)
    raw = pd.read_csv(root / "fixture" / "raw" / str(meta["config"]["seed"]) / "calendar.csv")
    raw.date = pd.to_datetime(raw.date)
    calendar = pd.concat([raw.assign(state_id=s, snap=raw["snap_" + s]) for s in ["CA", "TX"]])
    predicted = forecast(bundle, history, calendar)
    keys = ["store_id", "item_id", "horizon"]
    columns = ["prediction", "p10", "p50", "p90", "p95"]
    expected = pd.read_parquet(bundle / "holdout.parquet")
    pd.testing.assert_frame_equal(
        predicted.set_index(keys)[columns].sort_index(),
        expected.set_index(keys)[columns].sort_index(),
        atol=1e-6,
        rtol=1e-6,
    )
    scores = json.loads((bundle / "metrics.json").read_text(encoding="utf-8"))["holdout"]
    for name, value in point(expected).items():
        if not np.isclose(value, scores[name]):
            raise ValueError(f"score mismatch: {name}")
    if (search / "trials.json").read_bytes() != (bundle / "trials.json").read_bytes():
        raise ValueError("trial history changed")
    count = 0
    with sqlite3.connect((root / "tracking.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        for run in [search, bundle]:
            records = json.loads((run / "runs.json").read_text(encoding="utf-8"))
            for row in records:
                status = db.execute(
                    "select status from runs where run_uuid=?", (row["run_id"],)
                ).fetchone()
                if status != ("FINISHED",):
                    raise ValueError("incomplete MLflow record")
                count += 1
    print(
        f"Verified {count} finished MLflow runs and unchanged trials. "
        f"Matched {len(expected)} forecasts and point metrics."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("search", type=Path)
    args = parser.parse_args()
    check(args.bundle, args.search)
