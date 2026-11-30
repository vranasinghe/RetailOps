# ADR-0004: MLflow aliases for champion and challenger

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Implemented in Phase 04. Aliases are set through the registry client. Stage transition APIs are not called.

## Context

The brief requires a model registry with champion and challenger roles, approval history, and rollback. MLflow model-registry stages (`None`, `Staging`, `Production`, `Archived`) have been deprecated since MLflow 2.9 in favor of aliases, tags, and version numbers. The current registry documentation describes aliases and the URI form `models:/<name>@<alias>`.

MLflow 3.18.0 (4 November 2026) requires Python `>=3.10`. A database-backed tracking store is required for a shared registry. PostgreSQL is the chosen backend. See ADR-0003 and ADR-0005.

## Decision

Use MLflow 3.18.0 tracking and the Model Registry.

- Registered model name for the forecaster: `retailops-demand`.
- Alias `champion` is the version the inference service is allowed to load.
- Alias `challenger` is the version under evaluation. It does not receive traffic.
- Approval state lives in the application table `model_approvals`. Moving an alias is a consequence of an approved decision, not a substitute for it.
- Stage transition APIs are not part of the design.

Rollback reassigns `champion` to the previous known-good version and reloads the inference cache only after the artifact check passes. A failed reload keeps the process on the already loaded champion.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Registry stages | Deprecated since MLflow 2.9 and limited to four fixed names. |
| Filesystem folder called `production/` | No lineage to the training run, dataset checksum, or metrics. |
| A second registry inside PostgreSQL that stores the model bytes | Duplicates MLflow and complicates artifact integrity. The application stores references and decisions only. |

## Consequences

- Serving code loads `models:/retailops-demand@champion`.
- Tags such as `evaluation_status` and `dataset_version` are recorded on the model version.
- Milestone 04 must prove alias reassignment against a real tracking server before the API exposes promotion.
