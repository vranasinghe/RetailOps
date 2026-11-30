"""Flow names, timeout budgets, and the retraining concurrency limit.

Timeouts are budgets from the architecture note. They are not measured runtimes.
"""

from __future__ import annotations

INGESTION = "p01-ingestion"
VALIDATION = "p02-validation"
FEATURES = "p03-features"
TRAINING = "p04-training"
EVALUATION = "p05-evaluation"
FORECAST = "p06-forecast"
MONITORING = "p07-monitoring"
RETRAINING = "p08-retraining"
DEPLOYMENT = "p09-deployment"

FLOW_NAMES = (
    INGESTION,
    VALIDATION,
    FEATURES,
    TRAINING,
    EVALUATION,
    FORECAST,
    MONITORING,
    RETRAINING,
    DEPLOYMENT,
)

# Seconds. P01–P03 30 min, P04–P05 2 h, P06 30 min, P07 20 min, P08 3 h, P09 10 min.
TIMEOUT_SECONDS: dict[str, int] = {
    INGESTION: 30 * 60,
    VALIDATION: 30 * 60,
    FEATURES: 30 * 60,
    TRAINING: 2 * 60 * 60,
    EVALUATION: 2 * 60 * 60,
    FORECAST: 30 * 60,
    MONITORING: 20 * 60,
    RETRAINING: 3 * 60 * 60,
    DEPLOYMENT: 10 * 60,
}

RETRAINING_LIMIT = "retraining"
RETRAINING_LIMIT_SLOTS = 1
WORK_POOL = "retailops-process"
