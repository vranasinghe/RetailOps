"""File identity and data-root confinement."""

from __future__ import annotations

import hashlib
from pathlib import Path


class DataPathError(ValueError):
    """A caller asked to read a path outside the configured data root."""


def sha256_file(path: Path) -> str:
    """Hash file bytes. The caller has already confined `path` to the data root."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_inside_root(root: Path, raw: Path) -> Path:
    """Resolve `raw` and reject paths that escape `root`."""
    if any(part == ".." for part in raw.parts):
        raise DataPathError("path traversal is not allowed")
    root_resolved = root.resolve()
    if raw.is_absolute():
        candidate = raw.resolve()
    else:
        from_root = (root_resolved / raw).resolve()
        from_cwd = (Path.cwd() / raw).resolve()
        if from_cwd.is_relative_to(root_resolved):
            candidate = from_cwd
        else:
            candidate = from_root
    if not candidate.is_relative_to(root_resolved):
        raise DataPathError("path is outside the data root")
    if not candidate.is_file():
        raise DataPathError(f"file does not exist: {candidate.name}")
    return candidate
