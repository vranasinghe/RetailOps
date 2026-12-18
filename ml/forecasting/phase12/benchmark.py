"""Offline evaluation with disjoint tuning, selection, calibration and final windows."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd
import yaml

from ml.forecasting.cli import resolve_report
from ml.forecasting.holdout import load_locked_holdout
from ml.forecasting.phase12.demand import cold_backtest
from ml.forecasting.phase12.design import Fold, design, schedule
from ml.forecasting.phase12.experiment import optimize
from ml.forecasting.phase12.fixture import synthetic
from ml.forecasting.phase12.models import MODELS, choose, predict, route, select
from ml.forecasting.phase12.scores import breakdown, hierarchy, intervals, point
from ml.forecasting.phase12.tracking import Ledger, provenance, write
from ml.ingestion.paths import sha256_file
from ml.training_gate import load_training_frame

DAYS = list(range(1, 29))


def evaluate(
    fold: Fold,
    stage: str,
    parameters: dict[str, dict[str, Any]],
    ledger: Ledger,
    names: tuple[str, ...] = MODELS,
) -> pd.DataFrame:
    predictions = []
    for name in names:
        params = parameters.get(name, {})
        rows, model, elapsed = predict(name, fold, params)
        ledger.record(stage, name, fold, params, rows, model, elapsed)
        predictions.append(rows)
    return pd.concat(predictions, ignore_index=True)


def run(config: dict[str, Any], real: bool = False, *, tune_only: bool = False) -> Path:
    if real:
        data = Path("data/m5/phase11").resolve()
        if not (data / "training.json").is_file():
            raise ValueError("BLOCKED: prepare authorized M5 with ml.ingestion.phase11 first")
        pin = json.loads((data / "training.json").read_text(encoding="utf-8"))
        if not str(pin["expected_source"]).startswith("m5:phase11:"):
            raise ValueError("real benchmark requires Phase 11 M5 provenance")
        report = resolve_report(data, pin["dataset_version"], pin["expected_source"])
        root = data.parent / "phase12"
    else:
        root = Path("data/mlflow/phase12").resolve()
        data = root / "fixture"
        report = synthetic(data, config["seed"])
    stride = config["stride"]
    if stride < 1 or report.training_row_count * 28 / stride > config["max_training_rows"]:
        raise ValueError("panel exceeds training row budget or invalid stride")
    if real and report.provenance.get("source_series") != 30490:
        raise ValueError("expected complete source provenance")
    history = load_training_frame(data, report)
    history["date"] = pd.to_datetime(history.date)
    last = history.date.max()
    origins = schedule(last)
    if (
        origins[0] - history.date.min()
    ).days < 56 or report.locked_row_count != 28 * report.series_count:
        raise ValueError("need six disjoint 28-day windows and a separate 28-day holdout")
    out = root / "runs" / uuid4().hex
    out.mkdir(parents=True)
    print("Local artifacts:", out, flush=True)
    meta = provenance(config, report.dataset_version, report.source)
    meta["input_hashes"] = report.file_checksums
    ledger = Ledger(root, out, meta)
    params = {
        name: {**config[name], "n_jobs": 1, "random_state": config["seed"]}
        for name in ("lightgbm", "xgboost")
    }
    params["tuned_lightgbm"] = optimize(
        root, ledger, [design(history, o, DAYS, stride) for o in origins[:2]], params["lightgbm"]
    )
    if tune_only:
        return out
    selection = pd.concat(
        [
            evaluate(design(history, o, DAYS, stride), "selection", params, ledger)
            for o in origins[2:5]
        ],
        ignore_index=True,
    )
    policy = select(selection)
    validation = {k: point(g) for k, g in selection.groupby("model")}
    selection.to_parquet(out / "validation.parquet", index=False)
    breakdown(selection).to_csv(out / "segments.csv", index=False)
    write(
        out / "decision.json",
        dict(
            policy=policy,
            overall=choose(selection),
            parameters=params,
            validation=validation,
            origins=origins,
            study=ledger.identity,
        ),
    )
    # Isolated exploratory comparison. Never enters selection, tuning or the final period.
    long = []
    for days_back in [208, 118]:
        origin = last - pd.Timedelta(days=days_back)
        if (origin - history.date.min()).days >= 118:
            long.append(
                evaluate(
                    design(history, origin, [56, 90], stride),
                    "experimental",
                    params,
                    ledger,
                    tuple(n for n in MODELS if n != "tuned_lightgbm"),
                )
            )
    if long:
        breakdown(pd.concat(long, ignore_index=True)).to_csv(out / "experimental.csv", index=False)
    calibration = design(history, origins[-1], DAYS, stride)
    cold = cold_backtest(calibration.history, calibration.test)
    cold.to_csv(out / "cold.csv", index=False)
    names = tuple(sorted(set(policy.values())))
    cal = route(evaluate(calibration, "calibration", params, ledger, names), policy)
    cal.to_parquet(out / "calibration.parquet", index=False)
    locked = load_locked_holdout(data, report)
    locked["date"] = pd.to_datetime(locked.date)
    final = design(pd.concat([history, locked], ignore_index=True), last, DAYS, stride)
    selected = route(evaluate(final, "final", params, ledger, names), policy)
    scored, quantiles = intervals(cal, selected)
    aggregate, summary = hierarchy(history, scored)
    aggregate.to_parquet(out / "hierarchy.parquet", index=False)
    scored.to_parquet(out / "holdout.parquet", index=False)
    breakdown(scored).to_csv(out / "holdout_segments.csv", index=False)
    metrics = dict(
        dataset=report.dataset_version,
        source=report.source,
        policy=policy,
        holdout=point(scored),
        quantiles=quantiles,
        hierarchy=summary,
        clipped=int(scored.clipped.sum()),
        cold={
            k: dict(
                n=len(g),
                available=int(g.prediction.count()),
                mae=float((g.prediction - g.target).abs().mean()) if g.prediction.count() else None,
            )
            for k, g in cold.groupby("scenario")
        },
    )
    write(out / "metrics.json", metrics)
    write(
        out / "quantiles_by_horizon.json",
        {str(h): intervals(cal, g)[1] for h, g in selected.groupby("horizon")},
    )
    write(
        out / "checksums.json",
        {
            p.relative_to(out).as_posix(): sha256_file(p)
            for p in sorted(out.rglob("*"))
            if p.is_file()
        },
    )
    print(json.dumps(metrics["holdout"]))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/models/phase12.yaml"))
    parser.add_argument("--real", action="store_true", help="Require the pinned Phase 11 M5 panel")
    parser.add_argument(
        "--tune-only", action="store_true", help="Stop before selection or holdout access"
    )
    args = parser.parse_args()
    run(
        yaml.safe_load(args.config.read_text(encoding="utf-8")), args.real, tune_only=args.tune_only
    )
