"""Failures the flows record. These are raised inside tasks so the task state is failed."""

from __future__ import annotations


class DatasetRejected(RuntimeError):
    """The dataset outcome is not trainable. Training must not start."""


class EvaluationRejected(RuntimeError):
    """Acceptance gates did not pass. No alias is moved."""


class DeploymentRefused(RuntimeError):
    """Activation was refused. The champion alias is left unchanged."""


class RetrainingRefused(RuntimeError):
    """A retraining request is missing or the dataset cannot be trained."""


class UnimplementedDependency(RuntimeError):
    """The flow reached a component that a later phase has to provide."""

    def __init__(self, component: str, phase: str, detail: str) -> None:
        self.component = component
        self.phase = phase
        self.detail = detail
        super().__init__(f"{component} depends on {phase}. {detail}")
