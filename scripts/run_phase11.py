"""Prepare and evaluate a Phase 11 panel using the current project environment."""

import subprocess
import sys
from pathlib import Path

from ml.ingestion.phase11 import prepare


def run(root: Path) -> None:
    """Publish the validated dataset before starting the locked evaluation."""
    root = root.resolve()
    prepare(root)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ml.forecasting.cli",
            "--data-root",
            "data/m5/phase11",
            "--config",
            "data/m5/phase11/training.json",
            "--output",
            "data/m5/phase11/model",
            "--figures",
            "data/m5/phase11/figures",
        ],
        cwd=root,
        check=True,
    )


if __name__ == "__main__":
    run(Path.cwd())
