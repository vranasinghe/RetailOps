# Historical inventory replay methodology

## Evidence and reproduction

All published paths are synthetic. This exercise measures simulated inventory decisions on one item at one store per run. It does not use real M5 observations or establish realized savings. M5 sales can censor demand during stockouts. They cannot supply historical stock, replenishment constraints, supplier reliability or realized costs. For future authorized historical work, pass chronological pre-window units, subsequent sales proxy and separately simulated delays to scripts.phase18.replay. Fit only on that prefix. Keep the source, dates, exclusions and assumptions separate. Do not regenerate the public synthetic dashboard with restricted data.

From the checkout root with the locked Python 3.12 environment on PowerShell run

```powershell
$env:PYTHONPATH='apps/api'
$env:OMP_NUM_THREADS='1'
.venv\Scripts\python -m scripts.evaluate18
.venv\Scripts\python -m pytest -q tests/test_phase18.py tests/test_phase13.py
```

The script writes [run records](../reports/phase18_runs.jsonl), [results](../reports/BUSINESS_IMPACT_EVALUATION.md) and apps/web/src/lib/impact.json. Rebuild the web app to refresh /impact. Each record contains seven decisions and a path key. scripts.evaluate18.sample regenerates all inputs using that scenario, seed and window.

## Simulation contract

Use 12 seeds (0 through 11) with two independent 28-day paths per seed and 84 prior observations. The two windows are independent simulated replications, not consecutive historical calendar periods. NumPy default_rng uses [18, seed, window] for weekly Poisson rates 6, 7, 7, 8, 10, 13, 9. A separate [19, seed, window] stream assigns each order day a common uniform delay draw. Each policy resets to identical opening lots, demand and potential lead times. Across scenarios the random inputs are intentionally shared.

Opening inventory is 32. Review every four days from day zero. Each order costs 300 plus 100 per unit, limited to 16,000 per review and multiples of four. Capacity is 120 including open orders. Base lead is three days with a 25% chance of three extra days. Life is 100 days including the receipt day. Charge four per closing unit-day, 350 per unmet unit and 35 per expiry. All amounts are assumed minor units. Dashboard amounts divide by 100.

On each day receive due lots, decide before seeing demand, assign the realized delay, serve demand by earliest expiry, discard expiring leftovers and charge closing stock. Sales are lost without backorders. Full simulated demand becomes visible after the day, even if service fails. Only quantities of open orders reach the policy. For the optimizer, an overdue order is assumed to arrive on the current selling day. Realized delivery dates stay private. Use the opening acquisition value plus purchase spend less full acquisition credit on usable ending stock and undelivered orders. This optimistic terminal assumption ignores cancellation and future spoilage. The finite-horizon planning score charges full purchase cost without terminal credit. The independent replay uses the same terminal convention for every policy.

## Policies

- Deterministic uses the existing decide function with a 14-day mean, three days of lead coverage, five safety units and physical stock. It ignores review spacing and open orders in its target. This weak comparator can exaggerate improvements.
- Moving average covers lead plus review with the same mean, five safety units and full inventory position. Seasonal naive repeats the last week. LightGBM replaces the forecast while preserving that rule.
- LightGBM fits 24 trees with up to six leaves on pre-window weekday, lag seven and trailing 14-day mean. Within each review, repeat the past week for longer lags and freeze the mean. No endpoint observations are used for fitting. The new item starts with eight units of assumed daily demand and switches to the available mean. No LightGBM model is fitted for that cold start.
- Probabilistic adds mean delay demand and a 1.28 standard deviation buffer from independent daily demand and lead variance. This normal approximation is not an empirically calibrated quantile. Fixed buffer substitutes five units. No delay allowance omits delay terms. Ignore open orders omits inbound quantities from the target alone. Capacity always reserves open orders.
- Cost optimized enumerates feasible packs including zero using the Phase 13 assess function, with a ten-day horizon and eight equally weighted paths. Combine four lead draws matching the configured late fraction with two demand shifts of plus or minus trailing 28-day population SD divided by the square root of seven, clipped at zero. Lowest expected planning cost wins with smaller orders winning ties. This is a rolling heuristic without a global optimality guarantee.

Stress tests change one assumption at a time. Double the final 18 days of demand, triple days 15 through 21, raise late probability to 75%, lower budget to 2,700 or capacity to 44, thin demand with independent 25% retention, remove opening stock and history for launch, raise holding to 70 or shortage to 1,200, or shorten life to four days. Scenarios are equally replicated without real-world frequency weights.

## Metrics and uncertainty

Stockout events count transitions into consecutive unmet-demand spells. Stockout days count every day with unmet units. Lost units equal demand less served. Fill is served units divided by demand. Cycle service is the fraction of four-day review periods with no loss. Average inventory is mean post-expiry closing stock. Turnover divides served units by average inventory for the 28 days. Excess is the average positive closing balance above 32 units, a fixed reference. Holding, ordering, shortage and expiration costs multiply stock-days, nonzero orders, lost units and expired units by their respective rates. Add net acquisition as defined above to obtain operating cost. The purchase column is gross spend.

Report unweighted means of defined path metrics. Zero denominator ratios are undefined, excluded from means and represented as null when unavailable. Improvements use 100 times the difference between baseline and proposed means divided by baseline mean. Event reduction counts spells, which can merge during severe shortages. Read alongside lost units and fill.

For each scenario subtract proposed cost from baseline on matched paths, then average both differences within each seed. Report mean, median, sample SD, worst and best of those 12 blocks. Resample whole seed blocks 5,000 times with replacement using seed 180 and report percentile limits at 2.5 and 97.5%. Intervals describe uncertainty in simulated mean cost differences conditional on these assumptions. They exclude model selection, real-world uncertainty and multiple-comparison adjustments. No daily independence assumption is required.