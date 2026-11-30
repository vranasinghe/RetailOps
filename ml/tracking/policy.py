"""Acceptance policy loaded from YAML. Thresholds are settings, not measured results."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class AcceptancePolicy:
    """Configurable promotion rules from ADR-0010."""

    registered_model_name: str
    feature_pipeline_version: str
    allowed_dataset_outcomes: tuple[str, ...]
    min_wape_improvement: float
    critical_categories: tuple[str, ...]
    max_category_wape_regression: float
    max_latency_p95_ms: float

    @classmethod
    def from_mapping(cls, payload: dict[str, Any]) -> AcceptancePolicy:
        return cls(
            registered_model_name=str(payload["registered_model_name"]),
            feature_pipeline_version=str(payload["feature_pipeline_version"]),
            allowed_dataset_outcomes=tuple(
                str(item) for item in payload["allowed_dataset_outcomes"]
            ),
            min_wape_improvement=float(payload["min_wape_improvement"]),
            critical_categories=tuple(str(item) for item in payload["critical_categories"]),
            max_category_wape_regression=float(payload["max_category_wape_regression"]),
            max_latency_p95_ms=float(payload["max_latency_p95_ms"]),
        )


def load_policy(path: Path) -> AcceptancePolicy:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("acceptance policy must be a mapping")
    return AcceptancePolicy.from_mapping(loaded)
