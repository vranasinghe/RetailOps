"""File locks and staging cleanup for one data root on one machine.

The locks are lock files created with O_CREAT | O_EXCL, which is atomic on local
NTFS and POSIX filesystems. A lock whose owner process no longer exists is stale
and is removed. They are not distributed locks: two machines sharing a network
drive are outside the supported deployment.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psutil

OWNER_FILE = "owner.json"
# A lock file that cannot be read is treated as stale after this many seconds. It
# can only be unreadable if its writer died between creating and writing it.
UNREADABLE_LOCK_GRACE_SECONDS = 30.0


class LockTimeout(RuntimeError):
    """Another ingestion held the lock for longer than the wait allowed."""


def pid_alive(pid: int) -> bool:
    """True when a process with this id is running. PID reuse is a known limitation."""
    return pid > 0 and bool(psutil.pid_exists(pid))


def _owner_pid(path: Path) -> int | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return int(payload["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _is_stale(path: Path) -> bool:
    pid = _owner_pid(path)
    if pid is not None:
        return not pid_alive(pid)
    try:
        age = time.time() - path.stat().st_mtime
    except FileNotFoundError:
        return False
    return age > UNREADABLE_LOCK_GRACE_SECONDS


@contextmanager
def file_lock(path: Path, *, timeout: float = 1800.0, poll: float = 0.05) -> Iterator[None]:
    """Hold `path` as a lock file for the duration of the block."""
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            # Windows reports PermissionError while another process deletes the file.
            if _is_stale(path):
                try:
                    path.unlink(missing_ok=True)
                except PermissionError:
                    time.sleep(poll)
                continue
            if time.monotonic() > deadline:
                raise LockTimeout(f"timed out waiting for {path.name}") from None
            time.sleep(poll)
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"pid": os.getpid(), "created": time.time()}, handle)
        break
    try:
        yield
    finally:
        _release(path)


def _release(path: Path, attempts: int = 200) -> None:
    """Delete the lock file. On Windows a reader holding it open blocks the delete briefly."""
    for _ in range(attempts):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.01)
    path.unlink(missing_ok=True)


def claim_staging(directory: Path) -> None:
    """Create a run's staging directory and record which process owns it."""
    directory.mkdir(parents=True, exist_ok=False)
    (directory / OWNER_FILE).write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")


def cleanup_staging(data_root: Path) -> list[str]:
    """Remove staging directories whose owner process has exited.

    Only direct child directories of `<data_root>/staging` that hold an owner file
    are considered. Links are unlinked, never followed. Returns the removed names.
    """
    staging = data_root / "staging"
    if not staging.is_dir() or staging.is_symlink():
        return []
    removed: list[str] = []
    for child in sorted(staging.iterdir()):
        if child.is_symlink():
            continue
        if not child.is_dir():
            continue
        owner = child / OWNER_FILE
        if not owner.is_file():
            continue
        pid = _owner_pid(owner)
        if pid is not None and pid_alive(pid):
            continue
        shutil.rmtree(child)
        removed.append(child.name)
    return removed
