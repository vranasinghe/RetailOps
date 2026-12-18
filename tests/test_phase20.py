"""Independent consistency checks on the committed synthetic evidence."""

import json
from collections import defaultdict
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
REPORTS = DOCS / "reports"


def test_paired_policy_evidence() -> None:
    paths: dict[tuple[str, int, int], dict[str, int]] = defaultdict(dict)
    for line in (REPORTS / "phase18_runs.jsonl").read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        group = paths[row["scenario"], row["seed"], row["window"]]
        assert row["policy"] not in group
        group[row["policy"]] = row["cost"]
    policies = {
        "Deterministic",
        "Moving average",
        "Seasonal naive",
        "LightGBM",
        "Probabilistic",
        "Cost optimized",
        "Fixed buffer",
        "No delay allowance",
        "Ignore open orders",
    }
    assert len(paths) == 264
    assert all(group.keys() == policies for group in paths.values())
    for scenario, baseline, expected in [
        ("Normal", "Deterministic", 36.95),
        ("Normal", "Probabilistic", 1.45),
        ("Demand surge", "Probabilistic", -1.98),
    ]:
        groups = [group for key, group in paths.items() if key[0] == scenario]
        assert len(groups) == 24
        base = sum(group[baseline] for group in groups)
        proposed = sum(group["Cost optimized"] for group in groups)
        assert round(100 * (base - proposed) / base, 2) == expected


def test_model_evidence() -> None:
    panel = REPORTS / "phase12_synthetic"
    metrics = json.loads((panel / "metrics.json").read_text(encoding="utf8"))
    trials = json.loads((panel / "trials.json").read_text(encoding="utf8"))
    assert len(trials) == len({trial["number"] for trial in trials}) == 5
    assert sorted(t["state"] for t in trials) == ["COMPLETE"] * 4 + ["PRUNED"]
    assert metrics["holdout"]["n"] == 24 * 28
    assert round(metrics["holdout"]["mae"], 6) == 1.735862
    assert round(metrics["holdout"]["wape"] * 100, 4) == 41.4682
    assert round(metrics["quantiles"]["coverage80"] * 100, 2) == 78.57


def test_release_accounting() -> None:
    audits = DOCS / "audits"
    matrix = (audits / "LIMITATION_TRACEABILITY_MATRIX.md").read_text(encoding="utf8")
    entries = [
        line.split("|")
        for line in matrix.splitlines()
        if line.startswith("L0") or line.startswith(("L1", "L2", "L3"))
    ]
    assert [row[0] for row in entries] == [f"L{i:02}" for i in range(1, 32)]
    for row in entries:
        assert len(row) == 9 and all(field.strip() for field in row)
        assert row[-1] in {
            "FIXED AND VERIFIED",
            "PARTIALLY FIXED",
            "BLOCKED",
            "IMPLEMENTED BUT UNVERIFIED",
            "NOT FIXED",
            "NOT APPLICABLE",
        }
        for name in row[4].split(", "):
            assert (DOCS.parent / name).exists()
        assert (DOCS.parent / row[5].split("::")[0]).is_file()
    card = (audits / "FINAL_SCORECARD.md").read_text(encoding="utf8")
    rows = [line.split("|") for line in card.splitlines() if line.startswith("| ")]
    marks = [(int(r[2]), int(r[3])) for r in rows if r[2].strip().isdigit()]
    assert len(marks) == 13 and sum(m for m, _ in marks) == 100
    assert all(0 <= score <= maximum for maximum, score in marks)
    assert f"**{sum(score for _, score in marks)}/100**" in card
