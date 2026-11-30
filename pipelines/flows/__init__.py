"""Flow entry points."""

from pipelines.flows.deployment import deployment_flow
from pipelines.flows.evaluation import evaluation_flow
from pipelines.flows.features import features_flow
from pipelines.flows.forecast import forecast_flow
from pipelines.flows.ingestion import ingestion_flow
from pipelines.flows.monitoring import monitoring_flow
from pipelines.flows.retraining import retraining_flow
from pipelines.flows.training import training_flow
from pipelines.flows.validation import validation_flow

__all__ = [
    "deployment_flow",
    "evaluation_flow",
    "features_flow",
    "forecast_flow",
    "ingestion_flow",
    "monitoring_flow",
    "retraining_flow",
    "training_flow",
    "validation_flow",
]
