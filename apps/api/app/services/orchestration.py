"""Pipeline start boundary.

`RecordingOrchestration` stores a request and starts nothing. It is the default.
`LocalProcessOrchestration` starts `python -m pipelines.cli` as a child process
for a fixed set of flows. Paths, the tracking store, and the training config come
from the API settings. A caller supplies only a dataset version and, for some
flows, one date, and each value is checked before a process starts.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from app.core.config import Settings


class OrchestrationGateway(Protocol):
    def accept(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> dict[str, str | None]: ...


@dataclass
class PipelineRefused(Exception):
    """The request names a flow or a parameter the API does not start."""

    status: int
    code: str
    detail: str

    def __str__(self) -> str:
        return self.detail


class RecordingOrchestration:
    """Records a pipeline request and starts nothing.

    `configured` is true when `RETAILOPS_PREFECT_API_URL` is set. Start flows with
    `python -m pipelines.cli`, or set `RETAILOPS_PIPELINE_RUNNER=local`.
    """

    def __init__(self, *, configured: bool) -> None:
        self.configured = configured

    def accept(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> dict[str, str | None]:
        del parameters
        return {
            "status": "recorded",
            "prefect_flow_run_id": None,
            "idempotency_key": idempotency_key,
        }


DATASET_VERSION = re.compile(r"^[0-9a-f]{16}$")
SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class FlowSpec:
    """One flow the API may start: its CLI command and the date it needs, if any."""

    command: str
    date_parameter: str | None = None
    date_option: str | None = None


# P01 reads raw files and P09 activates nothing, so the API does not start them.
# P05 needs a metrics path from a training run and is started from the CLI.
FLOWS: dict[str, FlowSpec] = {
    "p02-validation": FlowSpec("validate"),
    "p03-features": FlowSpec("features"),
    "p04-training": FlowSpec("train"),
    "p06-forecast": FlowSpec("forecast", "origin", "--origin"),
    "p07-monitoring": FlowSpec("monitor", "window_end", "--window-end"),
    "p08-retraining": FlowSpec("retrain"),
}

Spawner = Callable[[list[str], Path], int]


def _spawn(argv: list[str], log_path: Path, working_dir: Path) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("ab") as log:
        process = subprocess.Popen(  # noqa: S603 - fixed argument list, no shell
            argv,
            cwd=working_dir,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    return int(process.pid)


class LocalProcessOrchestration:
    """Start allowed flows as child processes of the API.

    The pipeline store row, written by the flow runner, is the record of the run.
    Idempotency and the retraining single-flight check stay in `pipelines.runner`.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        spawn: Spawner | None = None,
        working_dir: Path | None = None,
    ) -> None:
        self.settings = settings
        self.working_dir = working_dir or Path.cwd()
        self._spawn = spawn or (lambda argv, log: _spawn(argv, log, self.working_dir))

    def _refuse(self, code: str, detail: str, status: int = 422) -> PipelineRefused:
        return PipelineRefused(status, code, detail)

    def command(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> list[str]:
        """The argument list for one run. Raises `PipelineRefused` for anything else."""
        spec = FLOWS.get(flow_name)
        if spec is None:
            allowed = ", ".join(sorted(FLOWS))
            raise self._refuse("unknown_flow", f"the API starts only {allowed}")
        if not SAFE_KEY.fullmatch(idempotency_key):
            raise self._refuse(
                "invalid_parameter",
                "idempotency_key may use letters, digits, '.', '_' and '-' only",
            )
        allowed_names = {"dataset_version"} | (
            {spec.date_parameter} if spec.date_parameter else set()
        )
        extra = sorted(set(parameters) - allowed_names)
        if extra:
            raise self._refuse(
                "invalid_parameter", f"{flow_name} does not accept {', '.join(extra)}"
            )
        version = parameters.get("dataset_version", "")
        if not DATASET_VERSION.fullmatch(version):
            raise self._refuse(
                "invalid_parameter", "dataset_version must be 16 lowercase hex characters"
            )
        settings = self.settings
        data_root = str(Path(settings.data_root))
        argv = [
            sys.executable,
            "-m",
            "pipelines.cli",
            "--database",
            str(Path(settings.pipeline_db)),
            spec.command,
            "--data-root",
            data_root,
            "--dataset-version",
            version,
            "--key",
            idempotency_key,
        ]
        if spec.date_parameter and spec.date_option:
            raw = parameters.get(spec.date_parameter, "")
            try:
                parsed = date.fromisoformat(raw)
            except ValueError:
                raise self._refuse(
                    "invalid_parameter", f"{spec.date_parameter} must be a YYYY-MM-DD date"
                ) from None
            argv.extend([spec.date_option, parsed.isoformat()])
        tracking = settings.mlflow_tracking_uri or ""
        if flow_name == "p04-training":
            output = Path(settings.data_root) / "models" / "api" / idempotency_key
            argv.extend(["--config", settings.training_config, "--output-dir", str(output)])
        if flow_name == "p06-forecast":
            argv.extend(["--tracking-uri", tracking, "--model-name", settings.registered_model])
        if flow_name == "p08-retraining":
            if not tracking:
                raise self._refuse(
                    "not_configured",
                    "retraining needs RETAILOPS_MLFLOW_TRACKING_URI",
                    status=409,
                )
            argv.extend(
                [
                    "--request-id",
                    idempotency_key,
                    "--config",
                    settings.training_config,
                    "--tracking-uri",
                    tracking,
                ]
            )
        return argv

    def accept(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> dict[str, str | None]:
        argv = self.command(flow_name, idempotency_key, parameters)
        log_path = (
            Path(self.settings.data_root)
            / "pipelines"
            / "logs"
            / (f"{flow_name}-{idempotency_key}.log")
        )
        pid = self._spawn(argv, log_path)
        return {
            "status": "started",
            "prefect_flow_run_id": None,
            "idempotency_key": idempotency_key,
            "pid": str(pid),
            "log_path": str(log_path),
        }
