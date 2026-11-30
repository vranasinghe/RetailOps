"""Background forecast jobs."""

from __future__ import annotations

import threading
from pathlib import Path
from uuid import uuid4

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
from ml.ingestion.catalog import DatasetCatalog
from ml.serving.forecast import generate_forecast
from ml.training_gate import load_training_frame
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.tables import ForecastJobRow, ForecastRow
from app.services.cache import ChampionCache
from app.services.identity import now_text
from app.services.registry import RegistryGateway


class ForecastRunner:
    """Start a job and return before prediction finishes."""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        registry: RegistryGateway,
        cache: ChampionCache,
    ) -> None:
        self.sessions = sessions
        self.settings = settings
        self.registry = registry
        self.cache = cache

    def submit(self, job_id: str) -> None:
        thread = threading.Thread(target=self._run, args=(job_id,), daemon=True)
        thread.start()

    def _run(self, job_id: str) -> None:
        db = self.sessions()
        try:
            job = db.get(ForecastJobRow, job_id)
            if job is None:
                return
            version = self.registry.champion_version(self.settings.registered_model) or ""
            model = self.cache.get(
                version,
                lambda: self.registry.load_champion(self.settings.registered_model),
            )
            catalog = DatasetCatalog(self._catalog_path())
            try:
                report = catalog.get_by_version(job.dataset_version)
            finally:
                catalog.close()
            if report is None:
                raise ValueError(f"missing dataset {job.dataset_version}")
            history = load_training_frame(self._data_root(), report)
            horizons = [int(part) for part in job.horizons.split(",") if part]
            predictions = generate_forecast(history, job.origin, horizons, model)
            for prediction in predictions:
                db.add(
                    ForecastRow(
                        id=uuid4().hex,
                        job_id=job.id,
                        item_id=str(prediction["item_id"]),
                        store_id=str(prediction["store_id"]),
                        origin_date=str(prediction["origin_date"]),
                        target_date=str(prediction["target_date"]),
                        horizon=int(prediction["horizon"]),
                        prediction=float(prediction["prediction"]),
                        model_version=version,
                        dataset_version=job.dataset_version,
                        feature_pipeline_version=str(
                            prediction.get("feature_pipeline_version", FEATURE_PIPELINE_VERSION)
                        ),
                    )
                )
            job.model_version = version
            job.feature_pipeline_version = FEATURE_PIPELINE_VERSION
            job.status = "completed"
            job.finished_at = now_text()
            db.commit()
        except Exception as exc:
            db.rollback()
            failed = db.get(ForecastJobRow, job_id)
            if failed is not None:
                failed.status = "failed"
                failed.error = f"{type(exc).__name__}: {exc}"
                failed.finished_at = now_text()
                db.commit()
        finally:
            db.close()

    def _data_root(self) -> Path:
        return Path(self.settings.data_root)

    def _catalog_path(self) -> Path:
        return self._data_root() / "catalog" / "datasets.sqlite"
