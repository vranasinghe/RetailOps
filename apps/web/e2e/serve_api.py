"""Disposable API for the console tests.

The SQLite file is recreated on start. It does not point at the MLflow champion.
"""

from __future__ import annotations

import os
import shutil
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
data_root = e2e / "data"
if data_root.exists():
    shutil.rmtree(data_root)

os.environ["RETAILOPS_APP_DATABASE_URL"] = f"sqlite:///{app_db.as_posix()}"
os.environ["RETAILOPS_ADMIN_USERNAME"] = "ada"
os.environ["RETAILOPS_ADMIN_PASSWORD"] = "administrator-pass"
os.environ["RETAILOPS_MLFLOW_TRACKING_URI"] = ""
os.environ["RETAILOPS_MONITORING_DB"] = ""
os.environ["RETAILOPS_PIPELINE_DB"] = (e2e / "pipelines.sqlite").as_posix()
os.environ["RETAILOPS_PREFECT_API_URL"] = ""
os.environ["RETAILOPS_DATA_ROOT"] = data_root.as_posix()

from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture

import app.db.tables  # noqa: F401
from app.db.base import Base
from app.db.session import make_engine

# The console reads a real catalog row. The smoke fixture is synthetic, not M5.
fixture = write_synthetic_fixture(data_root / "raw" / "synthetic")
ingest(
    IngestRequest(
        data_root=data_root,
        profile="smoke",
        sales=fixture["sales"].relative_to(data_root),
        calendar=fixture["calendar"].relative_to(data_root),
        prices=fixture["prices"].relative_to(data_root),
        source=SYNTHETIC_SOURCE,
        license_note=SYNTHETIC_LICENSE,
    )
)

engine = make_engine(os.environ["RETAILOPS_APP_DATABASE_URL"])
Base.metadata.create_all(engine)
engine.dispose()

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010)
