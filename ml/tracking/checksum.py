"""Checksums for model artifact directories."""

from __future__ import annotations

import hashlib
from pathlib import Path


class ArtifactChecksumError(RuntimeError):
    """The downloaded artifact does not match the hash stored at registration."""


def directory_sha256(root: Path) -> str:
    """Hash file paths and bytes in sorted order."""
    digest = hashlib.sha256()
    files = sorted(path for path in root.rglob("*") if path.is_file())
    if not files:
        raise ArtifactChecksumError(f"no files to hash under {root}")
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def require_checksum(root: Path, expected: str) -> str:
    actual = directory_sha256(root)
    if actual != expected:
        raise ArtifactChecksumError(f"expected {expected} and computed {actual}")
    return actual
