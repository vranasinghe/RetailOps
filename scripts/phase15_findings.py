"""Convert local Trivy reports to a review ledger without environment or file paths."""

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def rows(image: str, report: dict[str, Any]) -> list[dict[str, str]]:
    results = []
    for target in report["Results"]:
        for item in target.get("Vulnerabilities") or []:
            severity = item["Severity"]
            fix = item.get("FixedVersion", "")
            blocker = "Test upstream fix" if fix else "No fix listed by scanner"
            urgent = severity in {"HIGH", "CRITICAL"}
            results.append(
                dict(
                    image=image,
                    ecosystem=target["Type"],
                    component=item["PkgName"],
                    installed=item["InstalledVersion"],
                    advisory=item["VulnerabilityID"],
                    severity=severity,
                    fix=fix,
                    reachability="Present in runtime image. Invocation unverified.",
                    mitigation="Block release. Restrict network and filesystem access."
                    if urgent
                    else "Restrict service access and monitor.",
                    blocker=blocker,
                    action="Update and rescan"
                    if fix
                    else "Review vendor status or replace component",
                )
            )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    entries = []
    for name in ["api", "web", "mlflow"]:
        path = args.directory / f"p15-{name}-final.json"
        entries.extend(rows(name, json.loads(path.read_text(encoding="utf8"))))
    if not entries:
        raise ValueError("no findings to summarize")
    with args.output.open("x", encoding="utf8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(entries[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(entries)
