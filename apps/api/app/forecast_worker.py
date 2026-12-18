"""Standalone worker for supervised execution with a hard process watchdog."""

import logging
import os
import threading
import time

from app.core.config import get_settings
from app.db.session import make_engine, make_sessions
from app.services.cache import ChampionCache
from app.services.forecast_jobs import LEASE, ForecastRunner
from app.services.registry import MlflowRegistry


def main() -> None:
    settings = get_settings()
    if (
        settings.demo_mode
        or not settings.resolved_database_url()
        or not settings.mlflow_tracking_uri
    ):
        raise SystemExit("non-demo worker requires application database and tracking URI")
    sessions = make_sessions(make_engine(settings.resolved_database_url()))
    runner = ForecastRunner(
        sessions, settings, MlflowRegistry(settings.mlflow_tracking_uri), ChampionCache()
    )
    while True:
        watchdog = threading.Timer(LEASE + 10, os._exit, args=(124,))
        watchdog.start()
        try:
            if not runner.once():
                time.sleep(1)
        except Exception:
            logging.exception("worker loop failed")
            time.sleep(5)
        finally:
            watchdog.cancel()


if __name__ == "__main__":
    main()
