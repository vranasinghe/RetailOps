"""Run a disposable synthetic M5-shaped replay. Never use local data."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repo))
    import pandas as pd
    import yaml
    from scripts.run_phase11 import run
    from tests.test_m5_ingestion import ACCEPTED_ON, write_m5_shaped

    with TemporaryDirectory(prefix="synthetic-phase11-") as tmp:
        root = Path(tmp)
        for path in ["params.yaml", "uv.lock", "configs/models/phase03.yaml"]:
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
        replay = root / "replay"
        replay.mkdir()
        for name in ("params.yaml", "uv.lock"):
            shutil.copyfile(root / name, replay / name)
        for name in ("configs", "ml", "data"):
            shutil.copytree(root / name, replay / name)
        run(root)
        run(replay)
        out = root / "data/m5/phase11"
        report = json.loads((out / "validation.json").read_text(encoding="utf-8"))
        metrics = json.loads((out / "model/metrics.json").read_text(encoding="utf-8"))
        assert report["extract"]["source"].startswith("synthetic:")
        assert report["extract"]["dataset_version"] == metrics["dataset"]["dataset_version"]
        repeated = replay / "data/m5/phase11"
        repeated_report = json.loads((repeated / "validation.json").read_text(encoding="utf-8"))
        assert repeated_report["extract"]["dataset_version"] == report["extract"]["dataset_version"]
        assert repeated_report["original_sha256"] == report["original_sha256"]
        path = "model/holdout_predictions.parquet"
        predictions = pd.read_parquet(out / path)
        assert len(predictions) == 90
        pd.testing.assert_frame_equal(predictions, pd.read_parquet(repeated / path))
        print("Synthetic only: matched dataset version and 90 holdout predictions.")


if __name__ == "__main__":
    main()
