"""Local-only experiment ledger with native model snapshots."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from importlib.metadata import version
from pathlib import Path
from typing import Any

import mlflow
import pandas as pd

from ml.forecasting.phase12.design import COLUMNS, SCHEMA, Fold
from ml.forecasting.phase12.scores import point
from ml.ingestion.paths import sha256_file


def write(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False, default=str), encoding="utf-8"
    )


def provenance(config: dict[str, Any], dataset: str, source: str) -> dict[str, Any]:
    packages = [
        "lightgbm",
        "xgboost",
        "numpy",
        "pandas",
        "pyarrow",
        "optuna",
        "mlflow",
        "scikit-learn",
    ]
    paths = [p for p in Path("ml").rglob("*.py")]
    return dict(
        config=config,
        dataset_version=dataset,
        source=source,
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        code={p.as_posix(): sha256_file(p) for p in sorted(paths)},
        dependencies={p: version(p) for p in packages},
        schema=SCHEMA,
        features=COLUMNS,
        hardware=[platform.platform(), platform.processor(), platform.python_version()],
        limitations="Offline only. Schedule assumed known. No live validation or approval.",
    )


class Ledger:
    def __init__(self, root: Path, out: Path, meta: dict[str, Any]) -> None:
        self.out = out
        self.meta = meta
        self.records: list[dict[str, Any]] = []
        # Retry an interrupted search or extend its budget without mixing code or datasets.
        identity = {k: v for k, v in meta.items() if k != "commit"}
        identity["config"] = {
            k: v for k, v in meta["config"].items() if k not in ("trials", "timeout_seconds")
        }
        self.identity = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        self.client = mlflow.MlflowClient(
            tracking_uri="sqlite:///" + (root / "tracking.sqlite").as_posix()
        )
        exp = self.client.get_experiment_by_name("phase12")
        self.experiment = (
            exp.experiment_id
            if exp
            else self.client.create_experiment(
                "phase12", artifact_location=(root / "artifacts").as_uri()
            )
        )
        write(out / "provenance.json", meta)

    def record(
        self,
        stage: str,
        name: str,
        fold: Fold,
        params: dict[str, Any],
        scored: pd.DataFrame,
        model: Any,
        elapsed: float,
    ) -> None:
        origin = str(fold.history.date.max().date())
        scores = point(scored)
        path = self.out / f"{stage}-{origin}-{name}"
        path.mkdir()
        artifact = path / "recipe.json"
        write(
            artifact,
            dict(
                model=name,
                parameters=params,
                category_codes=fold.codes.maps,
                training_cutoff=origin,
                identity=self.identity,
            ),
        )
        if model is not None:
            if name == "xgboost":
                artifact = path / "tree.json"
                model.save_model(str(artifact))
            else:
                artifact = path / "tree.txt"
                model.booster_.save_model(str(artifact))
        checksum = sha256_file(artifact)
        run = self.client.create_run(
            self.experiment,
            tags={
                "mlflow.runName": path.name,
                "source": self.meta["source"],
                "commit": self.meta["commit"],
                "schema": SCHEMA,
                "sha256": checksum,
                "dataset_version": self.meta["dataset_version"],
            },
        )
        rid = run.info.run_id
        record = dict(
            stage=stage,
            model=name,
            origin=origin,
            run_id=rid,
            sha256=checksum,
            seconds=elapsed,
            clipped=int(scored.clipped.sum()),
            metrics=scores,
            horizons=sorted(scored.horizon.unique().tolist()),
        )
        try:
            write(path / "result.json", record)
            self.client.log_artifacts(rid, str(path))
            self.client.log_artifact(rid, str(self.out / "provenance.json"))
            for k, v in params.items():
                self.client.log_param(rid, k, v)
            for k, v in {**scores, "seconds": elapsed, "clipped": record["clipped"]}.items():
                if v is not None:
                    self.client.log_metric(rid, k, float(v))
        except Exception:
            self.client.set_terminated(rid, "FAILED")
            raise
        self.client.set_terminated(rid)
        self.records.append(record)
        write(self.out / "runs.json", self.records)
