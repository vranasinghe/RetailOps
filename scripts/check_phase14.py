"""Validate benchmark evidence and display per-load SLO misses without averaging them away."""

import argparse
import json
import math
from pathlib import Path
from typing import Any

TARGETS = {"health": 100, "cached": 250, "uncached": 1000, "inventory": 500, "submit": 500}
ROUTES = set(TARGETS) | {"products", "dashboard"}


def check(data: dict[str, Any]) -> dict[int, list[str]]:
    rounds = data["rounds"]
    levels = [10] if rounds == 20 else [1, 10, 25, 50, 100]
    rows = data["measurements"]
    expected = {(u, r) for u in levels for r in ROUTES}
    if len(rows) != len(expected) or {(r["users"], r["route"]) for r in rows} != expected:
        raise ValueError("incomplete or duplicated matrix")
    if data["batch"][0]["rows"] != 3 * data["series"]:
        raise ValueError("full panel batch count mismatch")
    failures: dict[int, list[str]] = {u: [] for u in levels}
    for row in rows:
        u, route = row["users"], row["route"]
        n = u * rounds
        success = row["status"].get("202" if route == "submit" else "200", 0)
        if (
            row["requests"] != n
            or sum(row["status"].values()) != n
            or n - success != row["errors"]
            or not math.isclose(row["error_pct"], 100 * (n - success) / n)
            or not math.isclose(row["rps"] * row["seconds"], n)
            or not 0 <= row["p50"] <= row["p95"] <= row["p99"] < math.inf
        ):
            raise ValueError(f"inconsistent evidence for {u} {route}")
        if route in TARGETS and row["p95"] >= TARGETS[route]:
            failures[u].append(f"{route} p95")
        if row["error_pct"] >= 1:
            failures[u].append(f"{route} errors")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    for file in args.files:
        print(file, check(json.loads(file.read_text(encoding="utf8"))))
