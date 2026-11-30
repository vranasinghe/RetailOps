# Phase 09 performance report

## Environment

| Item | Measured value |
|---|---|
| Machine | LENOVO 82WK |
| CPU | 13th Gen Intel Core i9-13900HX |
| RAM | 31.75 GB |
| Dataset | None. The server had an empty `RETAILOPS_DATABASE_URL`. |
| Model | None loaded. |
| Tool | Locust 2.47.0 |
| Profile | `HealthUser`, 5 users, spawn rate 2 per second |
| Duration | 30 seconds |
| Host | `http://127.0.0.1:8021` |
| Endpoints | `GET /health/live` and `GET /health/ready` |

## Locust console summary

| Name | Requests | Failures | Average ms | Min | Max | Median | 95% | 99% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `/health/live` | 781 | 0 (0.00%) | 3 | 1 | 70 | 3 | 5 | 9 |
| `/health/ready` | 279 | 0 (0.00%) | 3 | 1 | 86 | 3 | 5 | 6 |
| Aggregated | 1060 | 0 (0.00%) | 3 | 1 | 86 | 3 | 5 | 8 |

Error rate on the aggregated row: 0.00%. Request rate: 36.20 per second.

The saved CSV `docs/milestones/phase09-locust_stats.csv` records 1057 aggregated requests, 0 failures, 50% 3 ms, 95% 5 ms, and 99% 8 ms. The three-request difference is the console total versus the CSV written for the same run. Both say zero failures.

Six samples of the API process, about five seconds apart, stayed at 141.4–141.5 MB working set. CPU time on that process moved from 2.28125 seconds to 3.515625 seconds and then stayed at 3.515625 on the last sample.

## Targets

The lightweight metadata p95 in this run was 5 ms, which is below the 300 ms planning target. Single-request inference was not load-tested, so the 500 ms inference target is not claimed. Training was not issued over HTTP in this run. The existing pipeline tests still show a repeated idempotency key reuses the first row.

The API container image is 4614229703 bytes. That size is the practical resource problem for this stack, not the health-endpoint latency.
