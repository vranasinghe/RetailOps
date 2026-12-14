"""M5 Forecasting Accuracy files: discovery, chronology checks, and ingestion.

The operator downloads the files from Kaggle after accepting the competition rules.
This module never downloads anything. It finds the files in a directory inside the
data root, checks them against the published chronology, and hands them to the
same ingestion pipeline the synthetic fixture uses.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from ml.ingestion.catalog import IngestionReport
from ml.ingestion.paths import DataPathError, resolve_inside_root
from ml.ingestion.pipeline import IngestConfig, IngestRequest, ingest
from ml.ingestion.transform import DAY_COLUMN

M5_SOURCE_URL = "https://www.kaggle.com/competitions/m5-forecasting-accuracy/data"
M5_FIRST_DATE = date(2011, 1, 29)
CALENDAR_FILE = "calendar.csv"
PRICES_FILE = "sell_prices.csv"


@dataclass(frozen=True)
class SalesVariant:
    """One of the two labeled sales files and where its history ends."""

    name: str
    file_name: str
    last_day: int
    last_date: date


# Preferred first. The validation file is used only when the evaluation file is absent.
SALES_VARIANTS = (
    SalesVariant("evaluation", "sales_train_evaluation.csv", 1941, date(2016, 5, 22)),
    SalesVariant("validation", "sales_train_validation.csv", 1913, date(2016, 4, 24)),
)


class M5LayoutError(ValueError):
    """The M5 directory is missing a file or a column the ingestion needs."""


class M5ChronologyError(ValueError):
    """The files disagree with the published M5 day range or dates."""


@dataclass(frozen=True)
class M5Files:
    """The three files read from one M5 directory."""

    sales: Path
    calendar: Path
    prices: Path
    variant: SalesVariant


def _resolve_directory(data_root: Path, directory: Path) -> Path:
    if any(part == ".." for part in directory.parts):
        raise DataPathError("path traversal is not allowed")
    root = data_root.resolve()
    if directory.is_absolute():
        candidate = directory.resolve()
    else:
        # Same rule as resolve_inside_root: a path given from the working directory
        # wins when it lands inside the root, otherwise it is read from the root.
        from_cwd = (Path.cwd() / directory).resolve()
        candidate = from_cwd if from_cwd.is_relative_to(root) else (root / directory).resolve()
    if not candidate.is_relative_to(root):
        raise DataPathError("path is outside the data root")
    if not candidate.is_dir():
        raise M5LayoutError(f"M5 directory does not exist: {candidate.name}")
    return candidate


def discover_m5_files(data_root: Path, directory: Path) -> M5Files:
    """Find the M5 files. `sample_submission.csv` is not a training source and is ignored."""
    folder = _resolve_directory(data_root, directory)
    variant = next(
        (option for option in SALES_VARIANTS if (folder / option.file_name).is_file()), None
    )
    missing: list[str] = []
    if variant is None:
        missing.append(" or ".join(option.file_name for option in SALES_VARIANTS))
    for name in (CALENDAR_FILE, PRICES_FILE):
        if not (folder / name).is_file():
            missing.append(name)
    if missing or variant is None:
        raise M5LayoutError(f"missing M5 files: {', '.join(missing)}")
    root = data_root.resolve()
    return M5Files(
        sales=resolve_inside_root(root, folder / variant.file_name),
        calendar=resolve_inside_root(root, folder / CALENDAR_FILE),
        prices=resolve_inside_root(root, folder / PRICES_FILE),
        variant=variant,
    )


def check_chronology(files: M5Files) -> None:
    """Refuse files that do not match the published day range and dates.

    A mismatch is corrected in the documentation after reading the file, never by
    overriding the check.
    """
    header = pd.read_csv(files.sales, nrows=0).columns
    days = sorted(
        int(match.group(1)) for column in header if (match := DAY_COLUMN.fullmatch(str(column)))
    )
    expected = files.variant.last_day
    if days != list(range(1, expected + 1)):
        found = f"d_{days[0]} to d_{days[-1]} ({len(days)} columns)" if days else "no day columns"
        raise M5ChronologyError(f"{files.sales.name} must hold d_1 to d_{expected}; found {found}")

    try:
        calendar = pd.read_csv(files.calendar, usecols=["d", "date"])
    except ValueError as exc:
        raise M5LayoutError(f"{files.calendar.name} needs the columns d and date") from exc
    mapped = dict(zip(calendar["d"].astype(str), calendar["date"].astype(str), strict=True))
    for label, published in (
        ("d_1", M5_FIRST_DATE),
        (f"d_{expected}", files.variant.last_date),
    ):
        found_date = mapped.get(label)
        if found_date != published.isoformat():
            raise M5ChronologyError(
                f"{files.calendar.name} maps {label} to {found_date}; "
                f"the published M5 chronology says {published.isoformat()}"
            )


def m5_license_note(accepted_rules_on: date) -> str:
    """The note stored on every M5 dataset version."""
    return (
        f"M5 Forecasting Accuracy, {M5_SOURCE_URL}. "
        f"The operator attested on {accepted_rules_on.isoformat()} that they accepted "
        "the competition rules. Non-commercial use. Raw files are not redistributed."
    )


def ingest_m5(
    data_root: Path,
    m5_dir: Path,
    *,
    profile: str,
    accepted_rules_on: date,
    config: IngestConfig | None = None,
) -> IngestionReport:
    """Check the M5 files, then ingest one profile. Nothing is written if a check fails."""
    files = discover_m5_files(data_root, m5_dir)
    check_chronology(files)
    return ingest(
        IngestRequest(
            data_root=data_root,
            profile=profile,
            sales=files.sales,
            calendar=files.calendar,
            prices=files.prices,
            source=f"m5:{files.sales.stem}",
            license_note=m5_license_note(accepted_rules_on),
            config=config or IngestConfig(),
        )
    )
