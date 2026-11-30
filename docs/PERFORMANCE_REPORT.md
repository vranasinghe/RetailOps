# Performance report

**Date:** 2026-11-30

## Measurement that exists

Phase 09 ran Locust 2.47.0 for 30 seconds against `GET /health/live` and `GET /health/ready` on `127.0.0.1:8021`. Hardware printed by the run: LENOVO 82WK, 13th Gen Intel Core i9-13900HX, 31.75 GB RAM. Profile: 5 users, spawn rate 2.

Printed summary: `/health/live` 781 requests, `/health/ready` 279 requests, aggregated 1060 requests, 0 failures, average 3 ms, p50 3 ms, p95 5 ms, p99 8 ms, 36.20 requests per second.

CSV `docs/milestones/phase09-locust_stats.csv`: 1057 aggregated requests, 0 failures, 50% 3, 95% 5, 99% 8. The three-request gap between the console and the CSV is recorded as-is.

API working set during that run stayed about 141.4 to 141.5 MB.

Phase 10 did not repeat the Locust run.

## Measurement that does not exist

Forecast inference p95 was not measured. No throughput number for training or for the Next.js console is claimed. The API image size from Phase 09 is a disk measurement, not a latency measurement: `retailops-api:local` 4614229703 bytes, `retailops-web:local` 383020769 bytes, `retailops-mlflow:local` 1335532852 bytes.
