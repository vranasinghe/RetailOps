# Incident response runbook

**Date:** 2026-11-30  
**Audience:** The person running this workstation. There is no on-call rotation.

## Database unreachable

`GET /health/ready` returns 503 and `checks.database` is `unreachable`. The URL is not in the body. Confirm the Compose postgres container is healthy, or clear `RETAILOPS_DATABASE_URL` if you intended to run without it. The Phase 09 drill used port 1 and observed `unreachable` without the password in the check payload.

## Invalid dataset

Ingestion returns `FAIL` or `QUARANTINED`. Training and P02 refuse that version. Do not point `configs/models/phase03.yaml` at a failed version.

## Artifact checksum mismatch

`require_checksum` raises `ArtifactChecksumError`. Serving and activation stop. Do not delete the checksum file to force a load. Replace the artifact from a copy you trust, or select another registered version through the administrator API after demo mode is off.

## Duplicate pipeline start

`PipelineStore.begin` returns the existing row and `created` false. Leave the running row. Do not insert a second training run for the same idempotency key.

## Demonstration mode rejecting an operator

A 403 `demo_read_only` means the process was started with `RETAILOPS_DEMO_MODE=true`. Restart the API with the flag false. Do not weaken the middleware to finish one write.

## Suspected secret leak

Rotate the Postgres password, the Grafana password, and any administrator password that was typed into a shell that was logged. The repository scan does not prove a shell history is clean.

This runbook does not page an external team. None is configured.
