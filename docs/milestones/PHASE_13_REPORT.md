# Phase 13 · Advanced inventory optimization · 2026-12-18

**PASS for the eight offline acceptance checks · 100/100** (8 equally weighted checks). This score covers implementation and simulated evidence only. Operational validation remains open. No production release decision was made.

Branch `codex/phase-13-inventory-optimization` from 0efdbf1064f7e52ecd167bf6ce81cd8d2076b69e. Implementation c02cb4f979b3d16ccec41172ce60a1b1425ff906. Earlier unrelated work remained in the working tree during testing and was excluded from the commits.

## Objective and changes

Preserve the fixed comparator and add [uncertainty-aware replenishment](../inventory/REPLENISHMENT.md) with dated receipts, FEFO simulation, ABC–XYZ suggestions, supplier and shared resource constraints, economic comparisons and an audited human decision. Exact finite enumeration and bounded dynamic programming cover the supported search space without an additional solver.

New files include apps/api/app/services/replenishment/{__init__,classification,engine,inputs,portfolio,simulation}.py, apps/api/app/api/replenishment.py, apps/api/alembic/versions/0004_inventory_recommendations.py, apps/web/src/components/replenishment.tsx, apps/web/e2e/replenishment.spec.ts, tests/test_phase13.py, scripts/compare_phase13.py, this report, the linked guide, comparison and CSV.

Modified apps/api/app/api/{router,schemas}.py, apps/api/app/db/tables.py, apps/web/src/app/(console)/inventory/page.tsx, apps/web/e2e/serve_api.py and apps/web/playwright.config.ts. Test databases use isolated temporary directories. Installed Chrome is optional.

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Inventory math | Independent arithmetic and cost checks | Position 9, target 12, quantity 3, cost 30 and independent enumeration | test_manual_reconciliation, test_independent_cost_enumeration | PASS
Constraints | Valid integer cases, supply, storage, service, cash and dates | Individual and shared limits tested including FEFO | test_infeasible, test_shared_budget_allocation, test_fefo_and_shelf_limit | PASS
Outstanding orders | Count open balance once and respect timing | Partial receipts and separate lead and review windows reconciled | test_late_receipt_and_duplicate, test_policy_comparison_uses_each_receipt_window | PASS
Infeasibility | No unsafe fallback | Conflicts and search failures return distinct states | test_infeasible, test_bounded_search_fails_closed | PASS
Uncertainty | Buffer changes with demand and lead risk | Analytical and paired-path examples agree with hand calculations | test_closed_form_uncertainty, test_empirical_delays_and_newsvendor | PASS
Comparison | Reproducible baseline and alternatives | 24 series, tied quantities for four strategies | [Comparison](../reports/PHASE_13_POLICY_COMPARISON.md) | PASS
Simulation labels | Preserve origin | Console, snapshots and CSV identify simulation | replenishment.spec.ts, [CSV](../reports/PHASE_13_SIMULATED_POLICIES.csv) | PASS
Explanation | Trace inputs, costs, decision and changes | Version, snapshot, quantities, policy reasons and audited reviews | test_review_and_roles, test_reject_and_expire, test_policies_api | PASS

## Verification and security

Final targeted results total 71 passed, 0 failed, 0 skipped.

- pytest tests/test_phase13.py passed 35 in 5.62 seconds with one warning. Coverage.py reported 97% for app.services.replenishment and app.api.replenishment (493 statements, 17 missed).
- pytest tests/test_phase06.py, tests/test_phase10_demo.py and two deployment migration checks passed 22 with four warnings. Upgrade and downgrade checks used disposable databases.
- Vitest passed 12. Playwright passed both the 1280×800 and 390×844 Chrome viewport checks in 7.9 seconds on isolated servers. Earlier runs encountered browser availability, server lifecycle and ambiguous selectors. Repeated checks used installed Chrome, unique items and scoped review controls. Slow Windows server teardown required manual cleanup.
- Ruff, targeted mypy, Next route generation, TypeScript, ESLint and scripts/scan_secrets.py passed. No high-confidence credentials flagged. Tested role boundaries, CSRF, stale revisions, expiry and invalid manual quantities. No independent penetration test or full repository regression run.
- Simulated cost totaled 352308 minor units for constrained and order-up-to versus 598485 for fixed. Mean series fill was 89.83% versus 33.23%. Review horizons differ. No real-data, throughput or savings claim.

## Limitations and next steps

The console uses manual simulations. Advanced snapshots and portfolio allocations use the API. Source labels depend on callers. Approval does not refresh inventory, reserve shared resources or transmit purchase orders. The bounded search can decline large requests. Expiry is evaluated lazily. Persistent use requires applying migration 0004 to the intended database after backup. Existing application databases were left untouched.

Obtain authorized real demand data and separate inventory, supplier, cost, reservation and batch histories. Validate calibration and repeat the comparison across multiple replenishment cycles with matched calendars. M5 alone cannot establish operational feasibility. Before live procurement, integrate source authentication, transactional reservations, fresh stock checks and monitored expiry handling. Keep purchase execution disabled.
