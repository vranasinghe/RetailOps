"""Generate synthetic paired evidence and static dashboard data."""

import json
from pathlib import Path
from typing import Any

import numpy as np
from scripts.phase18 import POLICIES, SCENARIOS, fit, improvement, replay


def sample(name: str, seed: int, window: int) -> tuple[list[int], list[int], list[int]]:
    rng = np.random.default_rng([18, seed, window])
    rates = np.tile([6, 7, 7, 8, 10, 13, 9], 16)
    values = rng.poisson(rates)
    if name == "Intermittent":
        values *= rng.binomial(1, 0.25, len(values))
    if name == "Demand surge":
        values[-18:] *= 2
    if name == "Seasonal peak":
        values[-14:-7] *= 3
    h = [] if name == "New product" else values[:-28].tolist()
    p = SCENARIOS[name]
    delays = (np.random.default_rng([19, seed, window]).random(28) < p.late) * p.delay
    return h, values[-28:].tolist(), delays.tolist()


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for key in rows[0]:
        if key == "orders":
            continue
        vals = [r[key] for r in rows if r[key] is not None]
        out[key] = round(float(np.mean(vals)), 6) if vals else None
    return out


def main() -> None:
    result = {}
    evidence = []
    for name, p in SCENARIOS.items():
        runs: dict[str, list[dict[str, Any]]] = {k: [] for k in POLICIES}
        for seed in range(12):
            for window in range(2):
                h, d, delays = sample(name, seed, window)
                model = fit(h)
                for policy in POLICIES:
                    row = replay(policy, p, h, d, delays, model)
                    runs[policy].append(row)
                    evidence.append(
                        dict(scenario=name, seed=seed, window=window, policy=policy, **row)
                    )
        stats = {k: summarize(v) for k, v in runs.items()}
        base, prop = stats["Deterministic"], stats["Cost optimized"]
        delta = (
            np.array(
                [
                    a["cost"] - b["cost"]
                    for a, b in zip(runs["Deterministic"], runs["Cost optimized"], strict=True)
                ]
            )
            .reshape(12, 2)
            .mean(axis=1)
        )
        boot = np.random.default_rng(180).choice(delta, (5000, 12)).mean(axis=1)
        result[name] = dict(
            policies=stats,
            costChange=improvement(base["cost"], prop["cost"]),
            eventChange=improvement(base["events"], prop["events"]),
            mean=float(delta.mean()),
            median=float(np.median(delta)),
            sd=float(delta.std(ddof=1)),
            ci=np.percentile(boot, [2.5, 97.5]).tolist(),
            worst=float(delta.min()),
            best=float(delta.max()),
        )
        print(name, result[name]["costChange"], result[name]["eventChange"])
    Path("apps/web/src/lib/impact.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    folder = Path("docs/reports")
    (folder / "phase18_runs.jsonl").write_text(
        "".join(json.dumps(r, allow_nan=False) + "\n" for r in evidence)
    )
    lines = [
        "# Business impact evaluation",
        "",
        "Synthetic paths only. Positive changes favor the proposed policy. Costs in minor units. "
        "Intervals describe paired mean cost differences across seed blocks.",
        "",
        "Scenario | Cost % | Event % | Mean | Median | SD | 95% interval | Worst | Best",
        "---|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for name, r in result.items():
        lines.append(
            name
            + " | "
            + " | ".join(
                "n/a" if x is None else f"{x:.2f}"
                for x in [r["costChange"], r["eventChange"], r["mean"], r["median"], r["sd"]]
            )
            + f" | {r['ci'][0]:.1f} to {r['ci'][1]:.1f} | {r['worst']:.1f} | {r['best']:.1f}"
        )
    lines += [
        "",
        "## Choice of comparator",
        "",
        "The deterministic rule covers lead time only despite four-day reviews.",
        "The following comparison uses the stronger probabilistic policy instead.",
        "All results are synthetic. Positive values mean lower simulated costs.",
        "See the [assumptions](../business/INVENTORY_SIMULATION_METHODOLOGY.md).",
        "",
        "Scenario | Lowest mean cost | Proposed cost reduction vs probabilistic (%)",
        "---|---|---:",
    ]
    for name, r in result.items():
        group = r["policies"]
        winner = min(group, key=lambda key: group[key]["cost"])
        change = improvement(group["Probabilistic"]["cost"], group["Cost optimized"]["cost"])
        lines.append(
            f"{name} | {winner} | {change:.2f}"
            if change is not None
            else f"{name} | {winner} | n/a"
        )
    for name, r in result.items():
        lines += [
            "",
            "## " + name,
            "",
            "Policy | Cost | Events | Days | Lost | Fill | Cycle service | Inventory | Turnover | "
            "Excess | Holding | Orders cost | Shortage | Expiry | Purchase",
            "---|" + "---:|" * 14,
        ]
        for key, row in r["policies"].items():
            lines.append(
                key
                + " | "
                + " | ".join(
                    "n/a" if row[k] is None else f"{row[k]:.3f}"
                    for k in (
                        "cost events days lost fill service inventory turnover "
                        "excess holding ordering stockout expiration purchase"
                    ).split()
                )
            )
    (folder / "BUSINESS_IMPACT_EVALUATION.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
