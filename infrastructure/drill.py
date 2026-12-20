"""Self-contained disposable synthetic recovery exercise."""

import os
import secrets
import tempfile
import time
from pathlib import Path

from cryptography.fernet import Fernet
from recovery import compose, main, pg

TRAIN = """
import mlflow,json,hashlib,tempfile
from pathlib import Path
from sklearn.linear_model import LinearRegression
mlflow.set_tracking_uri("http://mlflow:5000")
with mlflow.start_run() as r:
    model=LinearRegression().fit([[1],[2],[3]],[3,5,7])
    p=Path('/tmp/model.json')
    p.write_text(json.dumps([model.coef_[0],model.intercept_]))
    mlflow.log_artifact(str(p),'model')
    mlflow.set_tag('digest',hashlib.sha256(p.read_bytes()).hexdigest())
    mlflow.set_tag('expected',str(model.predict([[4]])[0]))
    client=mlflow.MlflowClient()
    client.create_registered_model('Drill')
    client.create_model_version('Drill',r.info.artifact_uri+'/model',run_id=r.info.run_id)
"""
READ = """
import mlflow,json,hashlib,math
from pathlib import Path
mlflow.set_tracking_uri("http://mlflow:5000")
client=mlflow.MlflowClient()
v=client.get_model_version('Drill','1')
tags=client.get_run(v.run_id).data.tags
p=Path(client.download_artifacts(v.run_id,'model/model.json'))
assert hashlib.sha256(p.read_bytes()).hexdigest()==tags['digest']
a,b=json.loads(p.read_text())
assert math.isclose(4*a+b,float(tags['expected']))
print('verified prediction',4*a+b)
"""


def project(name):
    os.environ.update(
        COMPOSE_PROJECT_NAME=name,
        RETAILOPS_ENVIRONMENT="staging",
        STORE_KEY="models" + secrets.token_hex(5),
        RETAILOPS_MINIO_ROOT_USER="admin" + secrets.token_hex(5),
    )
    for key in ("STORE_SECRET", "RETAILOPS_POSTGRES_PASSWORD", "RETAILOPS_MINIO_ROOT_PASSWORD"):
        os.environ[key] = secrets.token_hex(20)


def start(*services):
    compose("up", "--no-build", "--wait", "--wait-timeout", "240", *services)


def run():
    suffix = secrets.token_hex(4)
    os.environ["BACKUP_KEY"] = Fernet.generate_key().decode()
    with tempfile.TemporaryDirectory() as tmp:
        project("staging-" + suffix)
        try:
            start("postgres", "mlflow", "web")
            compose("run", "--rm", "--no-deps", "-T", "api", "python", "-c", TRAIN)
            print(compose("exec", "-T", "api", "python", "-c", READ).decode())
            compose(
                "exec",
                "-T",
                "web",
                "node",
                "-e",
                "fetch('http://127.0.0.1:3000/login').then(r=>process.exit(r.ok?0:1))",
            )
            print("staging smoke passed")
            compose("stop", "api", "web", "mlflow")
            snap = time.monotonic()
            main("backup", Path(tmp))
        finally:
            compose("down", "-v")
        start_time = time.monotonic()
        project("restore-" + suffix)
        try:
            start("postgres", "minio")
            compose("run", "--rm", "minio-init")
            main("restore", next(Path(tmp).glob("*.enc")))
            start("mlflow", "web")
            print(
                pg(
                    "psql", "-U", "retailops", "-Atc", "select version_num from alembic_version"
                ).decode()
            )
            print(compose("exec", "-T", "api", "python", "-c", READ).decode())
            print(
                "Recovery seconds",
                time.monotonic() - start_time,
                "snapshot age at incident",
                start_time - snap,
            )
        finally:
            compose("down", "-v")


if __name__ == "__main__":
    run()
