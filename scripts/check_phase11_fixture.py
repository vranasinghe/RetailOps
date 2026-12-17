"""Run a disposable synthetic M5-shaped DVC integration test. Never use local data."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repo))
    import pandas as pd
    import yaml
    from tests.test_m5_ingestion import ACCEPTED_ON, write_m5_shaped

    env = dict(os.environ)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    env["DVC_NO_ANALYTICS"] = "1"
    with TemporaryDirectory(prefix="synthetic-phase11-") as tmp:
        root = Path(tmp)
        for path in ["params.yaml", "uv.lock", "configs/models/phase03.yaml", "phase11/dvc.yaml"]:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repo / path, root / path)
        shutil.copytree(repo / "ml", root / "ml", ignore=shutil.ignore_patterns("__pycache__"))
        raw = root / "data/raw/m5"
        write_m5_shaped(raw)
        prices = pd.read_csv(raw / "sell_prices.csv")
        orphan = (prices.store_id == "TX_2") & (prices.item_id == "HOBBIES_1_001")
        prices[~orphan].to_csv(raw / "sell_prices.csv", index=False)
        # Synthetic test metadata scoped to this disposable fixture.
        (root / "configs/m5.local.yaml").write_text(
            yaml.safe_dump(
                {
                    "m5": {
                        "profile": "smoke",
                        "accepted_rules_on": ACCEPTED_ON,
                        "synthetic_fixture": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        for args in (
            ["init", "--no-scm"],
            ["repro", "phase11/dvc.yaml"],
            ["repro", "phase11/dvc.yaml"],
        ):
            result = subprocess.run(
                [sys.executable, "-m", "dvc", *args],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                timeout=600,
                check=False,
            )
            if result.returncode:
                raise RuntimeError((result.stdout + result.stderr)[-1800:])
            print("Synthetic fixture:", *args, "exit", result.returncode)
        out = root / "data/m5/phase11"
        report = json.loads((out / "validation.json").read_text(encoding="utf-8"))
        metrics = json.loads((out / "model/metrics.json").read_text(encoding="utf-8"))
        assert report["extract"]["source"].startswith("synthetic:")
        assert report["extract"]["dataset_version"] == metrics["dataset"]["dataset_version"]
        assert len(pd.read_parquet(out / "model/holdout_predictions.parquet")) == 90
        print("Synthetic only: matched dataset version and 90 holdout predictions.")


if __name__ == "__main__":
    main()
