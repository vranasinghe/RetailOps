"""Generate one private environment file outside the checkout, once."""

import json
import re
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

stage, host, target = sys.argv[1:]
if stage not in {"local", "test", "staging", "demo"} or not re.fullmatch("[a-z0-9.-]+", host):
    raise ValueError("expected stage and bare DNS host")
path = Path(target).resolve()
if path.is_relative_to(Path(__file__).resolve().parents[1]):
    raise ValueError("use an external secrets directory")
with path.open("x") as out:
    path.chmod(0o600)
    values = {
        "COMPOSE_PROJECT_NAME": "ops-" + stage,
        "RETAILOPS_ENVIRONMENT": stage,
        "RETAILOPS_ALLOWED_ORIGINS": json.dumps(["https://" + host]),
        "PUBLIC_HOST": host,
        "BACKUP_KEY": Fernet.generate_key().decode(),
        "RETAILOPS_DEMO_MODE": "true" if stage == "demo" else "false",
    }
    for key in (
        "RETAILOPS_POSTGRES_PASSWORD",
        "RETAILOPS_GRAFANA_ADMIN_PASSWORD",
        "RETAILOPS_MINIO_ROOT_PASSWORD",
        "STORE_SECRET",
    ):
        values[key] = secrets.token_hex(24)
    for key in ("RETAILOPS_MINIO_ROOT_USER", "STORE_KEY"):
        values[key] = secrets.token_hex(9)
    for key, value in values.items():
        print(f"{key}='{value}'", file=out)
