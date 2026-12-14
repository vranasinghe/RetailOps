"""Command line for synthetic generation, ingestion, and EDA."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

import yaml

from ml.ingestion.catalog import IngestionReport
from ml.ingestion.m5 import M5ChronologyError, M5LayoutError, ingest_m5
from ml.ingestion.paths import DataPathError
from ml.ingestion.pipeline import IngestConfig, IngestRequest, ingest
from ml.ingestion.profiles import ProfileSelectionError
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture


def load_config(params_path: Path) -> IngestConfig:
    """Load thresholds from params.yaml."""
    payload = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    ingest_params = payload["ingest"]
    return IngestConfig(
        holdout_days=int(ingest_params["holdout_days"]),
        quarantine_series_fraction=float(ingest_params["quarantine_series_fraction"]),
        extreme_sales=int(ingest_params["extreme_sales"]),
        zero_fraction_warning=float(ingest_params["zero_fraction_warning"]),
    )


def _print_report(report: IngestionReport) -> None:
    print(json.dumps(asdict(report), indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RetailOps dataset ingestion")
    sub = parser.add_subparsers(dest="command", required=True)

    generate = sub.add_parser("generate-synthetic")
    generate.add_argument("--output", type=Path, required=True)

    run = sub.add_parser("ingest")
    run.add_argument("--data-root", type=Path, required=True)
    run.add_argument("--profile", required=True, choices=["smoke", "mvp", "extended", "full"])
    run.add_argument("--sales", type=Path, required=True)
    run.add_argument("--calendar", type=Path, required=True)
    run.add_argument("--prices", type=Path, required=True)
    run.add_argument("--source", default="local")
    run.add_argument("--license-note", required=True)
    run.add_argument("--params", type=Path, default=Path("params.yaml"))

    m5 = sub.add_parser("ingest-m5", help="Ingest the M5 files downloaded from Kaggle")
    m5.add_argument("--data-root", type=Path, required=True)
    m5.add_argument("--m5-dir", type=Path, required=True)
    m5.add_argument(
        "--profile",
        choices=["smoke", "mvp", "extended", "full"],
        help="Defaults to ingest.profile in params.yaml.",
    )
    m5.add_argument(
        "--accepted-rules-on",
        type=date.fromisoformat,
        required=True,
        help="Date (YYYY-MM-DD) you accepted the M5 competition rules on Kaggle.",
    )
    m5.add_argument("--params", type=Path, default=Path("params.yaml"))

    stage = sub.add_parser("stage-smoke")
    stage.add_argument("--data-root", type=Path, required=True)
    stage.add_argument("--params", type=Path, default=Path("params.yaml"))

    eda = sub.add_parser("eda")
    eda.add_argument("--data-root", type=Path, required=True)
    eda.add_argument("--trainable", type=Path, required=True)
    eda.add_argument("--holdout", type=Path, required=True)
    eda.add_argument("--output", type=Path, required=True)
    eda.add_argument("--source-label", required=True)
    eda.add_argument("--holdout-start", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate-synthetic":
            written = write_synthetic_fixture(args.output)
            print(json.dumps({name: str(path) for name, path in written.items()}, indent=2))
            return 0
        if args.command == "ingest":
            config = load_config(args.params) if args.params.is_file() else IngestConfig()
            report = ingest(
                IngestRequest(
                    data_root=args.data_root,
                    profile=args.profile,
                    sales=args.sales,
                    calendar=args.calendar,
                    prices=args.prices,
                    source=args.source,
                    license_note=args.license_note,
                    config=config,
                )
            )
            _print_report(report)
            return 0 if report.training_allowed else 2
        if args.command == "ingest-m5":
            config = load_config(args.params) if args.params.is_file() else IngestConfig()
            report = ingest_m5(
                args.data_root,
                args.m5_dir,
                profile=args.profile or config_profile(args.params),
                accepted_rules_on=args.accepted_rules_on,
                config=config,
            )
            _print_report(report)
            return 0 if report.training_allowed else 2
        if args.command == "stage-smoke":
            config = load_config(args.params) if args.params.is_file() else IngestConfig()
            fixture = write_synthetic_fixture(args.data_root / "synthetic" / "smoke")
            report = ingest(
                IngestRequest(
                    data_root=args.data_root,
                    profile=config_profile(args.params),
                    sales=fixture["sales"],
                    calendar=fixture["calendar"],
                    prices=fixture["prices"],
                    source=SYNTHETIC_SOURCE,
                    license_note=SYNTHETIC_LICENSE,
                    config=config,
                )
            )
            _print_report(report)
            return 0 if report.training_allowed else 2
        if args.command == "eda":
            from ml.ingestion.eda import write_eda_charts

            summary = write_eda_charts(
                trainable_path=args.trainable,
                holdout_path=args.holdout,
                output_dir=args.output,
                source_label=args.source_label,
                holdout_start=args.holdout_start,
            )
            print(json.dumps(summary, indent=2, sort_keys=True))
            return 0
    except (DataPathError, ProfileSelectionError, M5LayoutError, M5ChronologyError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    return 2


def config_profile(params_path: Path) -> str:
    if not params_path.is_file():
        return "smoke"
    payload = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    profile = str(payload["ingest"]["profile"])
    return profile


if __name__ == "__main__":
    raise SystemExit(main())
