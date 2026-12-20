"""M5 Forecasting Accuracy files: discovery, chronology checks, and ingestion.

The operator downloads the files from Kaggle after accepting the competition rules.
This module never downloads anything. It finds the files in a directory inside the
data root, checks them against the published chronology, and hands them to the
same ingestion pipeline the synthetic fixture uses.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from ml.ingestion.catalog import IngestionReport
from ml.ingestion.paths import DataPathError, resolve_inside_root
from ml.ingestion.pipeline import IngestConfig, IngestRequest, ingest
from ml.ingestion.transform import (
    ID_COLUMNS,
    REQUIRED_CALENDAR_COLUMNS,
    REQUIRED_PRICE_COLUMNS,
)

M5_COMPETITION_URL = "https://www.kaggle.com/competitions/m5-forecasting-accuracy"
M5_SOURCE_URL = f"{M5_COMPETITION_URL}/data"
M5_DATASET_NAME = "M5 Forecasting - Accuracy"
ATTESTATION_TYPE = "user_provided_attestation"
M5_RULES_URL = f"{M5_COMPETITION_URL}/rules"
# Official rules, section 7A (read 2026-12-15; rules updated 2020-03-24).
DATA_USE_TERMS = "non-commercial purposes only: the competition, academic research, education"
INTENDED_USE = (
    "Local model development and evaluation in RetailOps AI. "
    "Raw files are not redistributed, committed, or uploaded."
)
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


class M5AttestationError(ValueError):
    """The rules-acceptance date is missing, malformed, or in the future."""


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
    if candidate.exists() and not candidate.is_dir():
        raise M5LayoutError(f"M5 path is a file, not a directory: {candidate.name}")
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


DAY_LABEL = re.compile(r"^d_([1-9][0-9]*)$")
ISO_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
SALES_ID_COLUMNS = ("id", *ID_COLUMNS)


def published_date(day: int) -> date:
    """The calendar date of `d_<day>` in the published M5 chronology (d_1 is 2011-01-29)."""
    return M5_FIRST_DATE + timedelta(days=day - 1)


def read_header(path: Path) -> list[str]:
    """Return the raw header row. pandas would rename duplicate names, so it is not used."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            row = next(csv.reader(handle), None)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise M5LayoutError(f"{path.name} cannot be read: {type(exc).__name__}") from exc
    if not row or all(not cell.strip() for cell in row):
        raise M5LayoutError(f"{path.name} is empty or has no header row")
    return [cell.strip() for cell in row]


def _require_columns(path: Path, header: list[str], required: tuple[str, ...] | list[str]) -> None:
    duplicated = sorted({name for name in header if header.count(name) > 1})
    if duplicated:
        raise M5LayoutError(f"{path.name} repeats the columns {', '.join(duplicated)}")
    missing = [name for name in required if name not in header]
    if missing:
        raise M5LayoutError(f"{path.name} is missing the columns {', '.join(missing)}")


def check_sales_header(path: Path, last_day: int) -> None:
    """The sales header is the id columns, then d_1 .. d_<last_day> in order, once each."""
    header = read_header(path)
    day_numbers: list[int] = []
    others: list[str] = []
    for name in header:
        match = DAY_LABEL.fullmatch(name)
        if match:
            day_numbers.append(int(match.group(1)))
        elif name.startswith("d_"):
            raise M5ChronologyError(f"{path.name} has an invalid day identifier column {name}")
        else:
            others.append(name)
    unknown = [name for name in others if name not in SALES_ID_COLUMNS]
    if unknown:
        raise M5LayoutError(f"{path.name} has unexpected columns {', '.join(unknown)}")
    _require_columns(path, others, ID_COLUMNS)
    seen: set[int] = set()
    for number in day_numbers:
        if number in seen:
            raise M5ChronologyError(f"{path.name} has a duplicate day column d_{number}")
        seen.add(number)
    beyond = sorted(number for number in seen if number > last_day)
    if beyond:
        raise M5ChronologyError(
            f"{path.name} has an unexpected day column d_{beyond[0]} after d_{last_day}"
        )
    absent = [number for number in range(1, last_day + 1) if number not in seen]
    if absent:
        listed = ", ".join(f"d_{number}" for number in absent[:5])
        raise M5ChronologyError(
            f"{path.name} must hold d_1 to d_{last_day}; missing {listed}"
            + (f" and {len(absent) - 5} more" if len(absent) > 5 else "")
        )
    if day_numbers != sorted(day_numbers):
        raise M5ChronologyError(f"{path.name} lists its day columns out of order")


def check_calendar(path: Path, last_day: int) -> None:
    """Every calendar row maps d_k to the published date, with no gap from d_1 on.

    The original calendar runs to d_1969 (2016-06-19), past the last sales day. Rows
    after the last sales day are accepted as known future dates; they carry no sales.
    A calendar that stops at the last sales day is also accepted.
    """
    _require_columns(path, read_header(path), REQUIRED_CALENDAR_COLUMNS)
    calendar = pd.read_csv(path, usecols=["d", "date"], dtype=str, keep_default_na=False)
    labels = calendar["d"].str.strip()
    texts = calendar["date"].str.strip()
    numbers: list[int] = []
    for label in labels:
        match = DAY_LABEL.fullmatch(label)
        if match is None:
            raise M5ChronologyError(f"{path.name} has an invalid day identifier {label!r}")
        numbers.append(int(match.group(1)))
    repeated_days = labels[labels.duplicated()]
    if not repeated_days.empty:
        raise M5ChronologyError(
            f"{path.name} has a duplicate day identifier {repeated_days.iloc[0]}"
        )
    parsed: list[date] = []
    for label, text in zip(labels, texts, strict=True):
        try:
            if not ISO_DATE.fullmatch(text):
                raise ValueError(text)
            parsed.append(date.fromisoformat(text))
        except ValueError as exc:
            raise M5ChronologyError(
                f"{path.name} has an invalid date format for {label}: {text!r}; expected YYYY-MM-DD"
            ) from exc
    repeated_dates = texts[texts.duplicated()]
    if not repeated_dates.empty:
        raise M5ChronologyError(f"{path.name} has a duplicate date {repeated_dates.iloc[0]}")
    present = set(numbers)
    highest = max(numbers, default=0)
    if highest < last_day:
        raise M5ChronologyError(
            f"{path.name} ends at d_{highest}; the sales file needs d_1 to d_{last_day}"
        )
    gaps = [number for number in range(1, highest + 1) if number not in present]
    if gaps:
        raise M5ChronologyError(f"{path.name} is missing d_{gaps[0]}; days must be contiguous")
    for number, found in sorted(zip(numbers, parsed, strict=True)):
        expected = published_date(number)
        if found != expected:
            raise M5ChronologyError(
                f"{path.name} maps d_{number} to {found.isoformat()}; "
                f"the published M5 chronology says {expected.isoformat()}"
            )


def check_prices_header(path: Path) -> None:
    _require_columns(path, read_header(path), REQUIRED_PRICE_COLUMNS)


def check_chronology(files: M5Files) -> None:
    """Refuse files that do not match the published day range and dates.

    A mismatch is corrected in the documentation after reading the file, never by
    overriding the check. Runs before anything is read into the pipeline.
    """
    check_sales_header(files.sales, files.variant.last_day)
    check_calendar(files.calendar, files.variant.last_day)
    check_prices_header(files.prices)


def m5_license_note(accepted_rules_on: date) -> str:
    """The note stored on every M5 dataset version."""
    return (
        f"{M5_DATASET_NAME}, {M5_SOURCE_URL}. "
        f"The operator attested that they accepted the competition rules on "
        f"{accepted_rules_on.isoformat()}. This is a user-provided attestation; the project "
        "does not verify it. The official rules (section 7A) allow the competition data to "
        "be used for non-commercial purposes only, including the competition, academic "
        "research and education, and forbid redistributing it to anyone not participating "
        f"in the competition (section 7B): {M5_RULES_URL}. Raw files are not redistributed."
    )


def check_attestation(accepted_rules_on: date, *, today: date | None = None) -> date:
    """Refuse a missing or future acceptance date. The date is never filled in for the user."""
    if not isinstance(accepted_rules_on, date):
        raise M5AttestationError("the rules acceptance date is required (YYYY-MM-DD)")
    if accepted_rules_on > (today or date.today()):
        raise M5AttestationError(
            f"the rules acceptance date {accepted_rules_on.isoformat()} is in the future"
        )
    return accepted_rules_on


def m5_provenance(files: M5Files, accepted_rules_on: date) -> dict[str, object]:
    """Provenance stored with the dataset version. No local path is recorded."""
    return {
        "dataset_name": M5_DATASET_NAME,
        "source_url": M5_COMPETITION_URL,
        "data_page_url": M5_SOURCE_URL,
        "sales_variant": files.variant.name,
        "sales_last_day": f"d_{files.variant.last_day}",
        "sales_last_date": files.variant.last_date.isoformat(),
        "intended_use": INTENDED_USE,
        "rules_url": M5_RULES_URL,
        "data_use_terms": DATA_USE_TERMS,
        "attestation": {
            "type": ATTESTATION_TYPE,
            "accepted_rules_on": accepted_rules_on.isoformat(),
            "statement": "The operator states they accepted the Kaggle competition rules.",
            "independently_verified": False,
        },
    }


def ingest_m5(
    data_root: Path,
    m5_dir: Path,
    *,
    profile: str,
    accepted_rules_on: date,
    config: IngestConfig | None = None,
    source_root: Path | None = None,
) -> IngestionReport:
    """Check the M5 files, then ingest one profile. Nothing is written if a check fails.

    `source_root` is the directory `m5_dir` must sit inside; it defaults to `data_root`.
    Giving it lets real M5 outputs live under a data root of their own.
    """
    check_attestation(accepted_rules_on)
    allowed = source_root or data_root
    files = discover_m5_files(allowed, m5_dir)
    check_chronology(files)
    return ingest(
        IngestRequest(
            data_root=data_root,
            source_root=allowed,
            provenance=m5_provenance(files, accepted_rules_on),
            profile=profile,
            sales=files.sales,
            calendar=files.calendar,
            prices=files.prices,
            source=f"m5:{files.sales.stem}",
            license_note=m5_license_note(accepted_rules_on),
            config=config or IngestConfig(),
        )
    )
