# Replenishment decisions

## Running a simulation

Use the Inventory console as an administrator or ML engineer outside demo mode. Its inputs are simulated, including the constant daily forecast. Compare before saving. The existing forecast-job calculation remains available separately. For recorded snapshots, variable daily demand, purchase orders, dated lots, classification or joint allocations use the API. Source and model version are caller assertions. Supply forecasts available at the snapshot date and validate provenance upstream.

Before using persistent review, back up the selected application database and apply the existing Alembic upgrade workflow through revision 0004. Downgrading 0004 drops recommendation history. Snapshots contain commercial data. Limit database and backup access accordingly.

All routes below are relative to `/api/v1/replenishment`. Use the application session and CSRF token for writes. Example POST to `/preview` or `/recommendations` with money in integer minor units and physical quantities in units.

```json
{
  "item_id":"Item", "store_id":"Shop", "source":"simulated",
  "as_of":"2026-01-05", "model_version":"fixture", "on_hand":8,
  "reserved":2, "backorders":3, "reserved_in_backorders":1,
  "orders":[{"po_id":"P1","ordered":8,"received":3,"due":"2026-01-07"}],
  "supplier":{"supplier_id":"fixture","lead_days":2,"maximum":100,"available":true},
  "review_days":2, "budget":10000, "capacity":200, "forecast_sd":0,
  "costs":{"unit":10}, "daily_forecast":[3,3,3,3]
}
```

Five units remain on order. Four commitments remain after removing overlap. Position is 8 + 5 − 4 = 9. The reorder point is 6 and periodic target is 12. Order 3 for a purchase cost of 30. Continuous review would wait.

- Administrators and ML engineers can preview, allocate or create pending recommendations. Only positive, feasible recommendations can be saved. GET `/recommendations` or `/recommendations/{id}` includes decision, original inputs and change history. Business analysts can also read and classify.
- Administrators POST `/recommendations/{id}/review` with revision, action and note. Actions are modify (also send quantity), approve, reject and expire. A modification must satisfy the original protection gap and all hard checks. It needs a subsequent approval. A revision conflict requires a fresh read. Review actions and creation are audited. Pending and modified snapshots expire after 24 hours by default. Expiry is reflected on read and recorded on late review. No background sweeper runs.
- Approval records a decision only. It sends no order and reserves neither stock nor budget. Reconcile current data before purchasing. Reject stale decisions and create fresh snapshots.
- POST `/classify` accepts a store and series of item IDs, unit costs and daily histories. ABC uses prior cumulative share in descending order of annualized value (365 × mean demand × unit cost). XYZ uses population coefficient of variation and average interval between nonzero days. Thresholds a, b, x, y and intermittent are configurable. A/B/C suggest 98/95/90% service and 3/7/14 days, halved and floored to at least one day for Z. Apply the suggestions explicitly to a plan.
- POST `/allocate` accepts plans, budget and capacity. Use the same currency, space unit, snapshot date and source. Dynamic programming combines eligible packs for up to 12 distinct item-store pairs under total spend and the sum of rounded-up individual peak spaces. Peaks may occur on different days, so this is conservative. No partial plan is returned on failure. This advisory calculation has no batch approval.

## Decision rules

Each forecast starts the day after as_of and must span the longest lead plus review interval, up to 90 days. L lead days elapse before a new receipt on day L + 1. Existing receipts arrive before demand on their due date. Refresh overdue receipts. Reservations included in backorders must be identified. Open units count once in full position. Each policy window excludes late receipts and projected spoilage using the nominal forecast. The reorder trigger uses the lead window (at least one day), periodic protection uses lead plus review.

For approximately stationary, independent daily demand and supplier lead time, use z(service) × sqrt(days × sigma² + mean daily demand² × lead SD²). Sigma is the larger of population history SD and forecast error SD to avoid adding overlapping uncertainties. Lead SD defaults to zero without historical or explicit variation. Reliability is reported only from paired on-time and delivery counts. Weekdays start at Monday = 0.

For intermittent demand or correlated delays supply up to 30 equally weighted paths with paired lead_days and demand. Use the nonnegative difference between the nearest-rank service quantile and mean cumulative demand over each path's protection period. Service targets guide buffers. Use minimum_fill for a hard per-path constraint. Sparse scenarios can miss extreme events.

The fixed comparator uses max(0, mean forecast × lead + fixed safety − on hand). It ignores commitments, inbound stock, variability and review cadence. Reorder point closes the lead gap. Continuous review triggers below that point and orders to the longer target. Periodic review orders to that target on the review date. EOQ assumes steady positive demand, positive ordering and daily holding costs, and no shelf-life limit. Newsvendor uses the empirical post-lead demand quantile at underage / (underage + overage) for a single selling period. Unavailable strategies return null. Raw targets are rounded up to MOQ and packs for comparison. Inspect feasibility before using a comparator.

The constrained policy waits when protection and availability are satisfied. Otherwise it minimizes expected cost across eligible integer packs, preferring smaller ties. It checks supplier availability, ordering day, pack and quantity bounds, storage compatibility, peak space, spend, shelf life, final stock, commitments and fill. The cost ledger adds purchase, ordering, freight, end-of-day holding, lost margin, additional stockout penalty, incremental expiry and disposal. Exclude margin from penalties and previously charged costs from expiry. No terminal salvage credit. Without paths the cost estimate uses the point forecast.

Dated batches must reconcile with opening units for perishables. Supply expiry dates for all incoming perishable stock. Expiry dates are inclusive. First-expired-first-out withdrawals cover commitments before demand. Unserved new sales are lost. The shelf cap uses expected demand within the available shelf window plus commitments. Spoilage may still occur. M5 does not provide operational lot records.

Finite enumeration avoids an external solver for these bounded cases. More than 5,000 candidate packs, two million estimated work units or 100,000 joint transitions can yield optimization_failed. Infeasible means the rules conflict. Both return no recommendation. Use smaller independently valid scenarios or investigate the conflicting rules. Never treat these responses as zero orders.
