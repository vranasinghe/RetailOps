# ADR-0010: Human approval before champion promotion

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Implemented in Phase 04. Approval rows are stored in SQLite for local development. A failed gate does not move `champion`.

## Context

The brief forbids deploying a model only because drift was detected. It also asks for quality gates, challenger comparison, rollback, and an audit trail. Google's MLOps guidance distinguishes pipeline automation from unattended model release. This project aims at automated *training and evaluation* with an explicit human release decision.

## Decision

A candidate becomes `champion` only when all of the following are true:

1. The dataset version used for training has validation status `PASS` or `PASS_WITH_WARNINGS`. `FAIL` and `QUARANTINED` cannot train.
2. Feature contract tests and the leakage test passed for that feature pipeline version.
3. The model loads and its output schema matches the forecast contract.
4. Backtest WAPE is better than the seasonal naive baseline.
5. If a champion exists, backtest WAPE improves on that champion by a configured minimum (default 0.01 absolute WAPE, configurable, not a promise of real improvement).
6. No configured critical category regresses by more than its configured limit.
7. Inference smoke latency is inside the configured budget on the documented hardware. Missing measurements fail the gate.
8. An administrator records an approval. The API stores the approver, time, metric snapshot, and dataset checksum.

A failed gate leaves the current champion loaded. Rejection is a normal outcome and is audited.

Drift, schedule, new data, or a manual request may open a retraining run. None of them move the `champion` alias.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Automatic promotion when WAPE improves | Contradicts the approval requirement and can ship a model that wins a noisy backtest. |
| Promote using the locked holdout score | Makes the holdout part of selection. The holdout is reported after the decision. |
| Approval in the MLflow UI only | The application would not have an audit row it controls. MLflow remains the artifact authority; the application remains the decision authority. |

## Consequences

- Demo users can show a rejected challenger without damaging the champion.
- Default thresholds are engineering policy. They are not expected business results.
- The first champion has no incumbent. Gate 5 is skipped and recorded as "no incumbent." Gate 4 still applies.
