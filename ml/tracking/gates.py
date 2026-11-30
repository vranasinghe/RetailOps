"""Promotion gates. A failed check blocks champion and challenger assignment."""

from __future__ import annotations

from dataclasses import dataclass, field

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
from ml.forecasting.features import numeric_feature_columns
from ml.tracking.policy import AcceptancePolicy


@dataclass(frozen=True)
class GateCheck:
    name: str
    passed: bool
    detail: str


@dataclass
class GateReport:
    checks: list[GateCheck] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)

    def as_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "checks": [
                {"name": check.name, "passed": check.passed, "detail": check.detail}
                for check in self.checks
            ],
        }


def evaluate_gates(
    policy: AcceptancePolicy,
    *,
    dataset_outcome: str,
    feature_pipeline_version: str,
    feature_columns: list[str],
    leakage_passed: bool,
    contract_passed: bool,
    serialization_passed: bool,
    schema_passed: bool,
    candidate_wape: float | None,
    baseline_wape: float | None,
    folds_exclude_holdout: bool,
    champion_wape: float | None,
    category_wapes: dict[str, float | None],
    champion_category_wapes: dict[str, float | None],
    latency_p95_ms: float | None,
    lockfile_matches: bool,
) -> GateReport:
    """Apply the configured policy. Missing measurements fail the related check."""
    report = GateReport()
    allowed = ", ".join(policy.allowed_dataset_outcomes)
    report.checks.append(
        GateCheck(
            "dataset",
            dataset_outcome in policy.allowed_dataset_outcomes,
            f"outcome {dataset_outcome}; allowed {allowed}",
        )
    )
    version_ok = feature_pipeline_version == policy.feature_pipeline_version
    version_ok = version_ok and feature_pipeline_version == FEATURE_PIPELINE_VERSION
    report.checks.append(
        GateCheck(
            "feature_version",
            version_ok,
            feature_pipeline_version,
        )
    )
    expected = numeric_feature_columns()
    columns_ok = feature_columns == expected
    report.checks.append(
        GateCheck(
            "feature_compatibility",
            columns_ok and contract_passed and leakage_passed,
            f"columns_match={columns_ok}; contract={contract_passed}; leakage={leakage_passed}",
        )
    )
    report.checks.append(
        GateCheck(
            "serialization",
            serialization_passed and schema_passed,
            f"load={serialization_passed}; schema={schema_passed}",
        )
    )
    report.checks.append(
        GateCheck(
            "backtest_window",
            folds_exclude_holdout,
            "folds stay before the locked holdout" if folds_exclude_holdout else "holdout overlap",
        )
    )
    baseline_ok = (
        candidate_wape is not None and baseline_wape is not None and candidate_wape < baseline_wape
    )
    report.checks.append(
        GateCheck(
            "baseline",
            baseline_ok,
            f"candidate_wape={candidate_wape}; seasonal_naive_wape={baseline_wape}",
        )
    )
    if champion_wape is None:
        report.checks.append(GateCheck("improvement", True, "no incumbent"))
    else:
        improved = (
            candidate_wape is not None
            and champion_wape - candidate_wape >= policy.min_wape_improvement
        )
        report.checks.append(
            GateCheck(
                "improvement",
                improved,
                (
                    f"candidate_wape={candidate_wape}; champion_wape={champion_wape}; "
                    f"minimum_delta={policy.min_wape_improvement}"
                ),
            )
        )
    report.checks.extend(
        _category_checks(policy, category_wapes, champion_category_wapes, champion_wape is not None)
    )
    if latency_p95_ms is None:
        report.checks.append(GateCheck("latency", False, "missing measurement"))
    else:
        report.checks.append(
            GateCheck(
                "latency",
                latency_p95_ms <= policy.max_latency_p95_ms,
                f"p95_ms={latency_p95_ms}; budget_ms={policy.max_latency_p95_ms}",
            )
        )
    report.checks.append(
        GateCheck(
            "dependencies",
            lockfile_matches,
            "lockfile hash matches the run" if lockfile_matches else "lockfile hash differs",
        )
    )
    return report


def _category_checks(
    policy: AcceptancePolicy,
    category_wapes: dict[str, float | None],
    champion_category_wapes: dict[str, float | None],
    has_champion: bool,
) -> list[GateCheck]:
    checks: list[GateCheck] = []
    for category in policy.critical_categories:
        candidate = category_wapes.get(category)
        if candidate is None:
            checks.append(GateCheck(f"category:{category}", True, "category absent from this run"))
            continue
        if not has_champion or category not in champion_category_wapes:
            checks.append(
                GateCheck(f"category:{category}", True, "no champion value for this category")
            )
            continue
        champion = champion_category_wapes[category]
        if champion is None or candidate is None:
            checks.append(GateCheck(f"category:{category}", False, "missing category WAPE"))
            continue
        limit = champion + policy.max_category_wape_regression
        checks.append(
            GateCheck(
                f"category:{category}",
                candidate <= limit,
                f"candidate={candidate}; champion={champion}; limit={limit}",
            )
        )
    return checks
