# API performance decision

Phase 20 revalidated the recorded [sweep](PHASE_14_VALIDATION.json) and [confirmation](PHASE_14_CONFIRMATION.json) with scripts/check_phase14.py. This is a consistency check on prior measurements. No new throughput measurement was made.

| Load | Result | Interpretation |
|---|---|---|
| 1 and 10 clients | No threshold violations | Limited short local demonstration |
| 10 confirmation | 1,400 requests, zero failures, 354,660,352 bytes peak RSS | Uncached p50/p95/p99 629.3/733.5/752.4 ms, 15.6 RPS |
| 25 | Health, cached and uncached p95 failed | Do not extrapolate ten-client results |
| 50 and 100 | Same failures plus uncached errors and submission and inventory p95 failures | Overload response reached 503 |

The sweep recorded 67 errors in 2,604 attempts. The [protocol](PERFORMANCE_BENCHMARK.md) uses separate route runs and warm dependencies. Prediction serialization and queue time merit profiling before raising concurrency. Repeat the unchanged thresholds with PostgreSQL, competing workers, cold starts, mixed traffic and independent client hosts. Report backlog recovery and resource headroom.
