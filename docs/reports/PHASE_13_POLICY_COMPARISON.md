# One-cycle inventory comparison · simulated only

The verified Phase 12 synthetic bundle 88f7dd99d5874acd8c8f139ea37aa54e supplied 24 item-store forecasts for 28 consecutive days. Quantities were fixed before scoring the synthetic holdout. Calibration targets supplied demand history, forecast errors and opening stock (four days of mean demand, rounded). No real M5 or operational inventory data was used.

Policy | Series | Ordered units | Cost in minor units | Lost units | Mean series fill
---|---:|---:|---:|---:|---:
Fixed | 24 | 54 | 598485 | 2347 | 33.23%
Reorder point | 24 | 180 | 588652 | 2218 | 38.08%
Order up to | 24 | 2748 | 352308 | 89 | 89.83%
Continuous | 24 | 2748 | 352308 | 89 | 89.83%
Periodic | 24 | 2748 | 352308 | 89 | 89.83%
Constrained | 24 | 2748 | 352308 | 89 | 89.83%
EOQ subset | 14 | 1134 | 400020 | 1075 | 63.47%

All reported rows were feasible. EOQ excludes zero forecast means, so its totals cannot be compared with full-panel totals. Newsvendor requires distribution paths and was tested separately. Fill is an unweighted mean, with full fill for zero demand.

The four tied policies selected identical quantities for every item-store pair. Prefer the simpler order-up-to rule for this fixture when feasible. Use constraint checks before acting. This run provides no evidence of incremental benefit from cost search over that rule.

The fixed policy covers three lead days plus five safety units. Periodic protection includes another 25 days. Each method has just one opportunity to order, so short-window policies cannot replenish again. The exercise does not measure sustained policy performance or business savings. No terminal salvage value was credited. Validate with repeated decisions over matched review calendars before choosing an operational policy.

Scenario inputs per series include lead SD 1 day, realized lead 3 days, service 95%, MOQ 6, pack 3, maximum 600, capacity 700 and budget 100000. Unit purchase costs 100, ordering 500, freight 100, daily holding 1 and lost margin 250. No shelf life or shared resource contention was simulated here.

Reproduce locally with an existing verified bundle and a new output path in PowerShell.

```powershell
$env:PYTHONPATH = 'apps/api'
.venv\Scripts\python -m scripts.compare_phase13 data/mlflow/phase12/runs/88f7dd99d5874acd8c8f139ea37aa54e phase13-replay.csv
```

[Per-series evidence](PHASE_13_SIMULATED_POLICIES.csv) was reproduced byte for byte locally. The ignored model bundle is required for replay.
