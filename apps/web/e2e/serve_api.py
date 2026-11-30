"""Disposable API for the console tests.

The SQLite file is recreated on start. It does not point at the MLflow champion.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

e2e = ROOT / "data" / "e2e"
e2e.mkdir(parents=True, exist_ok=True)
app_db = e2e / "app.sqlite"
if app_db.exists():
    app_db.unlink()

os.environ["RETAILOPS_APP_DATABASE_URL"] = f"sqlite:///{app_db.as_posix()}"
os.environ["RETAILOPS_ADMIN_USERNAME"] = "ada"
os.environ["RETAILOPS_ADMIN_PASSWORD"] = "administrator-pass"
os.environ["RETAILOPS_MLFLOW_TRACKING_URI"] = ""
os.environ["RETAILOPS_MONITORING_DB"] = ""
os.environ["RETAILOPS_PIPELINE_DB"] = (e2e / "pipelines.sqlite").as_posix()
os.environ["RETAILOPS_PREFECT_API_URL"] = ""

from app.db.base import Base
from app.db.session import make_engine
import app.db.tables  # noqa: F401

engine = make_engine(os.environ["RETAILOPS_APP_DATABASE_URL"])
Base.metadata.create_all(engine)
engine.dispose()

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010)
