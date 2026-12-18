"""Command line for synthetic generation, ingestion, and EDA."""

from __future__ import annotations

import argparse
import json
import logging
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path

import yaml

from ml.ingestion.access import IncompleteArtifactsError
from ml.ingestion.catalog import IngestionReport
from ml.ingestion.locks import LockTimeout
from ml.ingestion.m5 import (
    M5AttestationError,
    M5ChronologyError,
    M5LayoutError,
    check_attestation,
    ingest_m5,
)
from ml.ingestion.paths import DataPathError
from ml.ingestion.pipeline import (
    IngestConfig,
    IngestConfigError,
    IngestRequest,
    SourceChangedError,
    ingest,
)
from ml.ingestion.profiles import ProfileSelectionError
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture

ISO_DAY = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def attestation_date(text: str) -> date:
    """Parse the rules-acceptance date strictly. It is never defaulted to today."""
    if not ISO_DAY.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a date in the form YYYY-MM-DD")
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a valid calendar date (YYYY-MM-DD)"
        ) from None
    try:
        return check_attestation(parsed)
    except M5AttestationError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def load_config(params_path: Path) -> IngestConfig:
    """Load thresholds and read sizes from params.yaml."""
    payload = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    ingest_params = payload["ingest"]
    defaults = IngestConfig()
    return IngestConfig(
        holdout_days=int(ingest_params["holdout_days"]),
        quarantine_series_fraction=float(ingest_params["quarantine_series_fraction"]),
        extreme_sales=int(ingest_params["extreme_sales"]),
        zero_fraction_warning=float(ingest_params["zero_fraction_warning"]),
        sales_chunk_rows=int(ingest_params.get("sales_chunk_rows", defaults.sales_chunk_rows)),
        price_chunk_rows=int(ingest_params.get("price_chunk_rows", defaults.price_chunk_rows)),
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
        "--source-root",
        type=Path,
        help="Directory the M5 files must be inside. Defaults to --data-root.",
    )
    m5.add_argument(
        "--profile",
        choices=["smoke", "mvp", "extended", "full"],
        help="Defaults to ingest.profile in params.yaml.",
    )
    attested = m5.add_mutually_exclusive_group(required=True)
    attested.add_argument(
        "--attestation-file",
        type=Path,
        help="Local YAML with m5.accepted_rules_on (and optionally m5.profile). "
        "Used by the real-M5 DVC stage; the file is gitignored.",
    )
    attested.add_argument(
        "--accepted-rules-on",
        type=attestation_date,
        help="The date (YYYY-MM-DD) you accepted the M5 competition rules on Kaggle. "
        "Recorded as your attestation; never filled in for you.",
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
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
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
            accepted = args.accepted_rules_on
            profile = args.profile
            if args.attestation_file is not None:
                accepted, file_profile = read_attestation_file(args.attestation_file)
                profile = profile or file_profile
            report = ingest_m5(
                args.data_root,
                args.m5_dir,
                profile=profile or config_profile(args.params),
                accepted_rules_on=accepted,
                config=config,
                source_root=args.source_root,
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
    except (
        DataPathError,
        ProfileSelectionError,
        M5LayoutError,
        M5ChronologyError,
        M5AttestationError,
        IngestConfigError,
        SourceChangedError,
        IncompleteArtifactsError,
        LockTimeout,
    ) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    return 2


def read_attestation_file(path: Path) -> tuple[date, str | None]:
    """Read `m5.accepted_rules_on` and `m5.profile` from a local YAML file."""
    if not path.is_file():
        raise M5AttestationError(
            f"{path.name} does not exist; copy configs/m5.local.example.yaml and fill it in"
        )
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    section = payload.get("m5") if isinstance(payload, dict) else None
    if not isinstance(section, dict) or "accepted_rules_on" not in section:
        raise M5AttestationError(f"{path.name} needs m5.accepted_rules_on (YYYY-MM-DD)")
    value = section["accepted_rules_on"]
    text = value.isoformat() if isinstance(value, date) else str(value)
    try:
        accepted = attestation_date(text)
    except argparse.ArgumentTypeError as exc:
        raise M5AttestationError(f"{path.name}: {exc}") from None
    profile = section.get("profile")
    return accepted, str(profile) if profile is not None else None


def config_profile(params_path: Path) -> str:
    if not params_path.is_file():
        return "smoke"
    payload = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    profile = str(payload["ingest"]["profile"])
    return profile


if __name__ == "__main__":
    raise SystemExit(main())
