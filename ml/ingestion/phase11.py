"""Restricted M5 preparation for the Phase 11 DVC pipeline."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from ml.ingestion.cli import load_config, read_attestation_file
from ml.ingestion.m5 import (
    M5Files,
    M5LayoutError,
    check_chronology,
    discover_m5_files,
    m5_license_note,
    m5_provenance,
)
from ml.ingestion.panel import LIMITS, METHOD, check_prices, choose, extract, inspect_sales
from ml.ingestion.paths import sha256_file
from ml.ingestion.pipeline import IngestRequest, ingest


def fingerprints(files: M5Files) -> dict[str, str]:
    return {p.name: sha256_file(p) for p in (files.sales, files.calendar, files.prices)}


def prepare(root: Path) -> dict[str, object]:
    data = root / "data"
    raw = data / "raw" / "m5"
    try:
        files = discover_m5_files(data / "raw", raw)
    except M5LayoutError as exc:
        raise ValueError(
            f"{exc}. Put authorized CSVs in data/raw/m5. See docs/data/M5_DATASET_GUIDE.md"
        ) from exc
    local = root / "configs/m5.local.yaml"
    accepted, profile = read_attestation_file(local)
    if profile is None or profile not in LIMITS:
        raise ValueError(f"m5.profile must be one of {list(LIMITS)}")
    params = root / "params.yaml"
    config = load_config(params)
    source = fingerprints(files)
    check_chronology(files)
    panel = inspect_sales(files, config.holdout_days)
    # Only the explicit, disposable 31-row test fixture can be a partial source.
    fixture = yaml.safe_load(local.read_text(encoding="utf-8"))["m5"].get("synthetic_fixture")
    origin: dict[str, object]
    if fixture is True:
        if len(panel) != 31 or profile != "smoke":
            raise ValueError("unexpected synthetic fixture shape")
        kind = "synthetic"
        origin = {"dataset_name": "Synthetic M5-shaped fixture"}
        license_note = "Invented test observations. No real retail data."
    else:
        if (
            len(panel) != LIMITS["full"]
            or panel.item_id.nunique() != 3049
            or panel.store_id.nunique() != 10
        ):
            raise ValueError("expected 30490 original M5 series, 3049 items and 10 stores")
        kind = "m5"
        origin = m5_provenance(files, accepted)
        license_note = m5_license_note(accepted)
    selected = choose(panel, profile)
    check_prices(files, panel)
    out = data / "m5" / "phase11"
    out.mkdir(parents=True, exist_ok=True)
    provenance = {
        **origin,
        "original_sha256": source,
        "panel_profile": profile,
        "selection_method": METHOD if profile != "full" else "all",
        "source_series": len(panel),
    }
    with TemporaryDirectory(dir=out) as temp:
        sales = files.sales
        if profile != "full":
            sales = Path(temp) / files.sales.name
            extract(files.sales, selected, sales)
        if fingerprints(files) != source:
            raise ValueError("M5 source changed during validation")
        # Full applies to the private extract. Do not filter the selected rows twice.
        report = ingest(
            IngestRequest(
                data_root=out,
                source_root=data,
                profile="full",
                sales=sales,
                calendar=files.calendar,
                prices=files.prices,
                source=f"{kind}:phase11:{profile}:{files.sales.stem}",
                license_note=license_note,
                config=config,
                provenance=provenance,
            )
        )
    if not report.training_allowed or report.provenance != provenance:
        raise ValueError(
            f"Rejected or stale catalog entry {report.dataset_version}: {report.reasons}"
        )
    if (
        report.series_count != len(selected)
        or report.row_count != len(selected) * files.variant.last_day
        or report.locked_row_count != len(selected) * config.holdout_days
    ):
        raise ValueError("published series or observation counts differ from expected panel")
    template = root / "configs/models/phase03.yaml"
    model = yaml.safe_load(template.read_text(encoding="utf-8"))
    model.update(dataset_version=report.dataset_version, expected_source=report.source)
    result = {
        "panel_profile": profile,
        "source_series": len(panel),
        "source_observations": len(panel) * files.variant.last_day,
        "original_sha256": source,
        "config_sha256": {p.name: sha256_file(p) for p in [local, params, template]},
        "extract": asdict(report),
    }
    for name, obj in [("validation.json", result), ("training.json", model)]:
        target = out / name
        with TemporaryDirectory(dir=out) as tmp:
            staged = Path(tmp) / name
            staged.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")
            staged.replace(target)
    return result


def main() -> int:
    try:
        result = prepare(Path.cwd())
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(json.dumps({"status": "BLOCKED", "error": str(exc)}))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
