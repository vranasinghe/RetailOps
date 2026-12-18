"""Train from a catalogued dataset version and write the measured report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from ml.forecasting.holdout import load_locked_holdout
from ml.forecasting.train import finish_selected, validate_candidates
from ml.forecasting.tuning import with_tuning_overrides
from ml.ingestion.catalog import DatasetCatalog
from ml.training_gate import load_training_frame


def load_config(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


class DatasetSourceError(ValueError):
    """The config declares a dataset source the resolved version does not have."""


def resolve_report(
    data_root: Path, dataset_version: str | None, expected_source: str | None = None
) -> Any:
    """Return the catalog report for `dataset_version`, or the latest trainable one.

    With `expected_source` (for example "m5:" in a real-data config) the version must be
    pinned and its `source` must start with that prefix, so real training can never fall
    back to the latest synthetic version.
    """
    if expected_source and not dataset_version:
        raise DatasetSourceError(
            f"config expects source {expected_source!r} but sets no dataset_version"
        )
    catalog = DatasetCatalog(data_root / "catalog" / "datasets.sqlite")
    try:
        if dataset_version:
            report = catalog.get_by_version(dataset_version)
        else:
            report = catalog.latest_trainable()
    finally:
        catalog.close()
    if report is None:
        raise ValueError("no trainable dataset version is registered")
    if expected_source and not str(report.source).startswith(expected_source):
        raise DatasetSourceError(
            f"dataset {report.dataset_version} has source {report.source!r}, "
            f"not {expected_source!r}"
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train RetailOps Phase 03 forecasts")
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--config", type=Path, default=Path("configs/models/phase03.yaml"))
    parser.add_argument("--output", type=Path, default=Path("models/phase03"))
    parser.add_argument("--figures", type=Path, default=Path("docs/eda/phase03"))
    parser.add_argument(
        "--tune",
        action="store_true",
        help="Run the Optuna study in the config's tuning block before selection.",
    )
    parser.add_argument("--n-trials", type=int, default=None, help="Trial budget per family.")
    args = parser.parse_args(argv)
    config = with_tuning_overrides(
        load_config(args.config), enable=args.tune, n_trials=args.n_trials
    )
    report = resolve_report(
        args.data_root, config.get("dataset_version"), config.get("expected_source")
    )
    history = load_training_frame(args.data_root, report)
    dataset = {
        "dataset_version": report.dataset_version,
        "profile": report.profile,
        "source": report.source,
        "license_note": report.license_note,
        "holdout_start": report.holdout_start,
        "training_row_count": report.training_row_count,
        "locked_row_count": report.locked_row_count,
        "file_checksums": report.file_checksums,
        "m5_mvp": report.source.startswith("m5") and report.profile == "mvp",
    }
    prepared = validate_candidates(history, config=config, dataset=dataset, figure_dir=args.figures)
    holdout = load_locked_holdout(args.data_root, report)
    payload = finish_selected(
        history,
        holdout,
        prepared,
        config=config,
        dataset=dataset,
        output_dir=args.output,
        figure_dir=args.figures,
    )
    print(
        json.dumps(
            {
                "dataset_version": payload["dataset"]["dataset_version"],
                "source": payload["dataset"]["source"],
                "profile": payload["dataset"]["profile"],
                "m5_mvp": payload["dataset"]["m5_mvp"],
                "selected_model": payload["selected_model"],
                "tuning": None
                if payload.get("tuning") is None
                else {
                    family: {
                        "best_wape": record["best_wape"],
                        "best_params": record["best_params"],
                        "n_complete": record["n_complete"],
                        "n_pruned": record["n_pruned"],
                    }
                    for family, record in payload["tuning"]["families"].items()
                },
                "validation_wape": {
                    name: payload["validation"]["models"][name]["wape"]
                    for name in payload["validation"]["models"]
                },
                "holdout": {
                    name: payload["holdout"][name]
                    for name in ("mae", "rmse", "wape", "rmsse", "forecast_bias", "n")
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
