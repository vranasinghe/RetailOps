# Performance benchmark · Phase 14 · 2026-12-18

## Scope and reproduction

These are synthetic local measurements. No Walmart M5 rows, hosted services or live customer actions were used. Run from the repository root in the locked project environment. Use fresh output names. No external target URL is accepted.

```powershell
$env:PYTHONPATH = "apps/api"
$env:OMP_NUM_THREADS = "1"
.venv\Scripts\python -m scripts.profile_phase14
.venv\Scripts\python -m scripts.load_phase14 matrix.json --groups 10
.venv\Scripts\python -m scripts.load_phase14 confirmation.json --groups 10 --rounds 20
.venv\Scripts\python scripts/check_phase14.py matrix.json confirmation.json
```

The last command validates counts, throughput, percentiles and HTTP outcomes. It prints objective misses by concurrency. A valid evidence file can contain failed objectives. Use --groups 1 for 24 series. During development the workspace also included earlier uncommitted ingestion changes. Verify dataset version when comparing another checkout.

### Test design

- Windows 11 build 26300, GenuineIntel family 6 model 183 stepping 1, 32 logical CPUs, 34,086,969,344 bytes RAM. This was a shared workstation. Other checks overlapped some intervals. Small timing differences are not statistically significant.
- Seed 42 with 420 days of generated calendar, prices, intermittent and seasonal sales. The large panel has 8 products across 30 stores, 392 trainable days, 94,080 trainable observations, 251,040 labeled rows and version 41c46b44fa33bd79. The locked holdout is excluded. A real single-threaded LightGBM regressor with 30 trees is fitted locally under fixture-lgbm-42. A fixture registry avoids remote MLflow latency. These checks assess serving speed, not accuracy.
- Async HTTPX closed-loop load driver and Uvicorn use separate event loops, real TCP on 127.0.0.1, a temporary SQLite database and one shared authenticated administrator session. Users represent simultaneous clients, not separate accounts. Each route runs separately without think time. Two requests per user per route in the sweep and 20 per user in the ten-user confirmation. Percentiles are nearest-rank over all attempts. The one-user sample is a smoke check. HTTP timeout 30 seconds.
- Each JSON cell includes elapsed seconds, requests per second, p50/p95/p99 in ms, maximum request body bytes, errors, status counts, process CPU, peak resident bytes and peak database checkouts. CPU includes client and server, with 100% equal to one logical core. Short intervals are subject to timer resolution. RSS is sampled approximately every 10 ms plus boundaries. Peak checked-out connections use SQLAlchemy events against a maximum of 15. GET bodies are empty. Protocol headers and query strings are excluded from payload sizes.
- Health uses /health/live. Products lists a page. Cached and refreshed POST /api/v1/forecast-series requests use CA_1, FOODS_1_001 and horizons 7/14/28. Refresh bypasses the response cache and repeats feature building and prediction with warm data and model. The inventory preview uses seven simulated daily forecasts. Dashboard reads grouped forecast status counts. Submission writes distinct three-horizon requests without an active consumer during the HTTP matrix. Worker timings are separate, from claim through commit. Mixed contention, login throughput, network latency, sustained backlog drainage and multi-host behavior remain unmeasured.

### Changes evaluated

1. A 50,000-row SQLite probe reads 50 rows by job, ordered by ID. EXPLAIN QUERY PLAN changed from a primary key index scan to a search on ix_forecast_page. The JSON records median time over 101 reads per plan. A separate ready-time index supports earliest-due claim scans. Unique task fingerprints and task-to-job foreign keys support deduplication. Short transactions publish a whole chunk and progress together. Paged results use bounded queries without per-row lookups. CSV export uses keyset pages. PostgreSQL execution plans and migration lock duration remain unverified.
2. An early 24-series run exhausted the 5+10 connection pool at 100 users. Its temporary SQLite file remained open at teardown, so no complete JSON survived. The logs showed 140 uncached and 200 submission errors out of 200 attempts each. Authentication now joins session and user and releases its connection before synchronous route dispatch. [24-series rerun](PHASE_14_AFTER.json) recorded 13 errors across 2,604 requests, all on refreshed inference.
3. [Before grouped kernels](PHASE_14_SCALE.json) and [after grouped kernels](PHASE_14_FINAL.json) used the same 240 series. Features took 3.738 and 2.958 s, full batches 1.155 and 0.498 s. Peak feature RSS increased from 500,588,544 to 505,311,232 bytes. The faster path retains first-seen group order. A shuffled, unequal-length panel tests exact parity against per-group calculations.
4. [Longer test](PHASE_14_REPEAT.json) found a 624 ms submission p95. Serializing SQLite submissions before checkout reduced it to 163 ms in the [repeat](PHASE_14_TEN.json). [Intermediate sweep](PHASE_14_MATRIX.json) also showed lower submission pool usage. PostgreSQL keeps concurrent writers. A 107 ms health p95 in that repeat prompted moving the constant-time handler off the synchronous worker pool.
5. Parquet, validated joins and chunked input reads are retained. The trainable Parquet used 100,449 bytes versus 15,613,044 in-memory frame bytes. Narrowing floating-point precision risks changing model inputs. Lazy partition pruning would require a revised verified-artifact contract and preserving global category codes. No partition rewrite or process parallelism was justified by this bounded panel. The full trainable frame and a grouped working copy must still fit memory. Avoid extrapolating to full M5.

## Results for implementation 5aa02f5

**Ten concurrent clients met the provisional targets in both final tests.** This is the highest demonstrated point for this short local workload. At 25 clients three p95 targets failed. At 50 and 100 clients the single-series endpoint returned 503 under pressure. The original targets remain unchanged.

[Final sweep](PHASE_14_VALIDATION.json) · 2,604 attempts over 40.35 measured seconds, 67 errors (2.57% across the full stress matrix), 463,450,112 bytes peak HTTP RSS and up to 10/15 connections. Latencies below are p95 milliseconds. The last column counts errors only on uncached forecasts. All other routes had zero errors.

Clients | Health | Products | Cached | Uncached | Submit | Inventory | Dashboard | Uncached errors
---:|---:|---:|---:|---:|---:|---:|---:|---:
1 | 12 | 20 | 7 | 69 | 13 | 9 | 8 | 0/2
10 | 45 | 112 | 114 | 616 | 141 | 129 | 116 | 0/20
25 | 135 | 290 | 309 | 1673 | 472 | 372 | 328 | 0/50
50 | 329 | 834 | 759 | 2900 | 941 | 733 | 650 | 24/100
100 | 734 | 1206 | 1371 | 5719 | 2295 | 1645 | 1129 | 43/200

[Final ten-client confirmation](PHASE_14_CONFIRMATION.json) · 1,400 requests over 24.18 measured seconds with no failures, below the 1% error target. Peak HTTP RSS was 354,660,352 bytes. Each row ran separately. Do not sum throughput across rows.

Route | Body bytes max | RPS | p50 ms | p95 ms | p99 ms | CPU % | Connections peak | p95 target ms
---|---:|---:|---:|---:|---:|---:|---:|---:
Health | 0 | 325.6 | 19.5 | 51.4 | 207.3 | 117.0 | 0 | <100
Products | 0 | 135.4 | 47.7 | 165.4 | 239.5 | 115.3 | 4 | Unspecified
Cached | 126 | 138.8 | 44.7 | 162.0 | 273.2 | 118.2 | 3 | <250
Uncached | 126 | 15.6 | 629.3 | 733.5 | 752.4 | 108.1 | 2 | <1000
Submit | 81 | 37.6 | 259.7 | 393.7 | 456.9 | 58.2 | 5 | <500
Inventory | 318 | 143.2 | 55.8 | 148.8 | 225.0 | 117.5 | 6 | <500
Dashboard | 0 | 185.1 | 44.8 | 86.8 | 141.7 | 127.3 | 10 | Unspecified

### Pipeline and worker measurements

The final sweep measured 1.109 s for ingestion, including 0.605 s transformation. Synthetic fixture plus ingestion took 1.532 s. Total fixture disk usage before creating the application DB was 859,028 bytes.

Stage | Seconds | CPU % | Peak RSS bytes
---|---:|---:|---:
Fixture plus ingestion | 1.532 | 94.9 | 327467008
Transformation within ingestion | 0.605 | 100.8 | 296861696
Verified Parquet read | 0.033 | 95.9 | 299692032
Features | 3.129 | 99.4 | 482942976
LightGBM fit | 0.983 | 101.7 | 495579136

Scope | Predictions | Seconds
---|---:|---:
Full 240-series panel | 720 | 0.510
Two stores | 48 | 0.095
FOODS category | 360 | 0.251
One product across stores | 90 | 0.109
One store | 24 | 0.090

The first batch includes cold data read. Later scopes reuse the loaded dataset. The worker was exercised via its synchronous claim method against the real queue. A hundred small inventory decisions took 0.113 s without HTTP overhead. The final SQLite page probe went from 2.144 to 0.050 ms median.

### Capacity decision

Keep the demonstration workload at or below ten concurrent clients under the tested conditions. The refresh path serializes prediction and bounds lock waiting to two seconds. End-to-end latency includes other queues, so it can exceed that bound. The short sample and single host cannot establish uptime, peak production capacity or statistical significance. Next test separate server and driver hosts with PostgreSQL, live registry checks, multiple independently supervised workers, mixed traffic, soak duration and real approved data. Monitor p99 as well as p95. For worker limits and recovery see the [operator guide](../operations/FORECAST_WORKER.md).
