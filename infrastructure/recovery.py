"""Offline single-VM snapshots for a quiescent, small installation."""

import io
import os
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent
DBS = ("retailops", "mlflow", "prefect")
OBJECTS = """
import boto3, os, sys, tarfile, io
s=boto3.client('s3',endpoint_url=os.environ['MLFLOW_S3_ENDPOINT_URL'])
b=os.environ['BUCKET']
if sys.argv[1]=='backup':
    with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as t:
        for page in s.get_paginator('list_objects_v2').paginate(Bucket=b):
            for obj in page.get('Contents',[]):
                key=obj['Key']
                info=tarfile.TarInfo(key)
                info.size=obj['Size']
                t.addfile(info,s.get_object(Bucket=b,Key=key)['Body'])
else:
    if s.list_objects_v2(Bucket=b,MaxKeys=1)['KeyCount']:
        raise ValueError('restore needs an empty bucket')
    with tarfile.open(fileobj=sys.stdin.buffer,mode='r|') as t:
        for info in t:
            s.put_object(Bucket=b,Key=info.name,Body=t.extractfile(info).read())
"""


def compose(*args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            "compose.yaml",
            "-f",
            "compose.vm.yaml",
            "--profile",
            "core",
            "--profile",
            "tracking",
            "--profile",
            "artifacts",
            *args,
        ],
        cwd=ROOT,
        input=data,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout


def pg(*args: str, data: bytes | None = None) -> bytes:
    return compose("exec", "-T", "postgres", *args, data=data)


def objects(mode: str, data: bytes | None = None) -> bytes:
    return compose(
        "run", "--rm", "--no-deps", "-T", "mlflow", "python", "-c", OBJECTS, mode, data=data
    )


def prune(directory: Path, limits: list[int]) -> None:
    files = sorted(directory.glob("snapshot-*.enc"), reverse=True)
    keep = set()
    for fmt, n in zip(("%Y%m%d", "%G%V", "%Y%m"), limits, strict=True):
        periods: set[str] = set()
        for path in files:
            stamp = datetime.strptime(path.stem, "snapshot-%Y%m%dT%H%M%S").strftime(fmt)
            if stamp not in periods and len(periods) < n:
                keep.add(path)
                periods.add(stamp)
    for path in set(files) - keep:
        path.unlink()


def main(mode: str, path: Path) -> None:
    cipher = Fernet(os.environ["BACKUP_KEY"].encode())
    if mode == "backup":
        limits = [
            int(os.getenv(k, v))
            for k, v in zip(("DAILY", "WEEKLY", "MONTHLY"), ("7", "4", "3"), strict=True)
        ]
        if min(limits) < 1:
            raise ValueError("positive retention required")
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        dest = path / datetime.now(UTC).strftime("snapshot-%Y%m%dT%H%M%S.enc")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as archive:
            for name in (*DBS, "objects"):
                content = (
                    objects(mode)
                    if name == "objects"
                    else pg("pg_dump", "-U", "retailops", "-Fc", name)
                )
                info = tarfile.TarInfo(name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
        with dest.open("xb") as stream:
            stream.write(cipher.encrypt(buf.getvalue()))
        main("verify", dest)
        prune(path, limits)
        print(dest)
        return
    if mode not in ("verify", "restore"):
        raise ValueError("use backup, verify or restore")
    raw = cipher.decrypt(path.read_bytes())
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        parts = {}
        for n in (*DBS, "objects"):
            entry = archive.extractfile(n)
            if entry is None:
                raise ValueError("missing snapshot member")
            parts[n] = entry.read()
    for db in DBS:
        pg("pg_restore", "--list", data=parts[db])
    with tarfile.open(fileobj=io.BytesIO(parts["objects"])) as store:
        print(len(store.getmembers()), "objects")
    if mode == "restore":
        if not os.environ["COMPOSE_PROJECT_NAME"].startswith("restore-"):
            raise ValueError("restore into a fresh restore-* project only")
        for db in DBS:
            if (
                pg(
                    "psql",
                    "-U",
                    "retailops",
                    "-d",
                    db,
                    "-Atc",
                    "SELECT count(*) FROM pg_tables "
                    "WHERE schemaname NOT IN ('pg_catalog','information_schema')",
                ).strip()
                != b"0"
            ):
                raise ValueError("target has existing tables")
        objects(mode, parts["objects"])
        for db in DBS:
            pg("pg_restore", "-U", "retailops", "--single-transaction", "-d", db, data=parts[db])


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
