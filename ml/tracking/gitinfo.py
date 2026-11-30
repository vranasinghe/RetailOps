"""Git identity for a training process. A missing repository is recorded, not invented."""

from __future__ import annotations

import subprocess
from pathlib import Path


def git_metadata(root: Path) -> dict[str, str]:
    """Return the HEAD commit and whether the worktree is dirty."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return {"git_commit": "unknown", "git_dirty": "true"}
    dirty = "true" if status.stdout.strip() else "false"
    return {"git_commit": commit.stdout.strip(), "git_dirty": dirty}
