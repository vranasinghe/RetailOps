import json
from dataclasses import replace
from pathlib import Path

import pytest
from scripts.evaluate18 import sample
from scripts.phase18 import BASE, POLICIES, fit, improvement, replay


@pytest.mark.parametrize("policy", POLICIES)
def test_information_boundary(policy: str) -> None:
    h, d, lags = sample("Normal", 1, 0)
    model = fit(h)
    original = replay(policy, BASE, h, d, lags, model)
    changed = replay(policy, BASE, h, d[:12] + [900] * 16, lags[:12] + [6] * 16, model)
    assert original["orders"][:4] == changed["orders"][:4]
    assert original == replay(policy, BASE, h, d, lags, model)
    assert sample("Normal", 1, 0) == (h, d, lags)


def test_stockout_spell_and_cycles() -> None:
    p = replace(BASE, opening=2, budget=0, review=2)
    r = replay("Deterministic", p, [], [2, 3, 4, 0], [0] * 4, None)
    assert r["lost"] == 7 and r["events"] == 1 and r["days"] == 2
    assert r["fill"] == pytest.approx(2 / 9) and r["service"] == 0
    assert r["cost"] == 7 * p.shortage + 2 * p.unit


def test_expiry_and_zero_denominators() -> None:
    p = replace(BASE, opening=4, life=1, budget=0)
    r = replay("Cost optimized", p, [], [0, 0], [0, 0], None)
    assert r["expired"] == 4 and r["holding"] == 0
    assert r["cost"] == 4 * (p.expiry + p.unit)
    assert r["fill"] is None and r["turnover"] is None and improvement(0, 0) is None


def test_constraints_and_terminal_credit() -> None:
    p = replace(BASE, opening=0, capacity=9, budget=1100)
    r = replay("Deterministic", p, [100], [0], [0], None)
    assert r["orders"] == [8] and r["ending"] == 8 and r["cost"] == p.fixed
    with pytest.raises(ValueError):
        replay("Deterministic", p, [], [-1], [0], None)


def test_dashboard_agrees_with_paths() -> None:
    data = json.loads(Path("apps/web/src/lib/impact.json").read_text())
    rows = [json.loads(s) for s in Path("docs/reports/phase18_runs.jsonl").read_text().splitlines()]
    assert len(rows) == 11 * 24 * 9
    for scenario, summary in data.items():
        for policy in POLICIES:
            group = [r for r in rows if r["scenario"] == scenario and r["policy"] == policy]
            assert len({(r["window"], r["seed"]) for r in group}) == 24
            assert summary["policies"][policy]["cost"] == pytest.approx(
                sum(r["cost"] for r in group) / 24
            )
