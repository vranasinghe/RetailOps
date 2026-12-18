# Phase 18 - Business impact validation

Branch codex/phase-18-business-validation, implementation bf1a5a861a7411a8ee97807194d9880e9dcbba55. Local synthetic acceptance PASS, 8/8 equally weighted checks (100/100). Production approval remains blocked by previous phases. No real data or live operations were used.

## Findings

Estimate cost and service differences under controlled replenishment assumptions. In the normal scenario the optimized rule reduced mean cost from 516.17 to 325.47 assumed currency units compared with the original heuristic. Mean fill rose from 59.5% to 97.2%. Average stock rose from 9.27 to 40.30 units and turnover fell from 16.28 to 6.05 over 28 days. The deterministic rule omits review coverage. The stronger probabilistic comparison reduces the cost advantage to 1.45%.

The optimized policy wins outright in six of eleven scenarios. Against probabilistic ordering it costs 1.98% more in the surge and 1.16% more for launches. Capacity restriction raises event frequency 1.02% versus the original rule. Intermittent demand has a mean cost reduction of 4.87 with a paired 95% interval from -6.98 to 17.18 currency units. The evidence is insufficient to prefer one rule universally.

## Implementation and evidence

Added scripts/phase18.py, scripts/evaluate18.py, 13 Python cases, static impact JSON, console page, UI and browser tests, and [methodology](../business/INVENTORY_SIMULATION_METHODOLOGY.md). Updated console navigation. Converted the Phase 17 report from Windows encoding to UTF-8 for repository checks. The [generated evaluation](../reports/BUSINESS_IMPACT_EVALUATION.md) and [run ledger](../reports/phase18_runs.jsonl) cover 2,376 runs. Reproduction instructions are in the methodology.

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Repeatability | Identical outputs | Three output hashes matched on repeat | Local SHA-256 comparison | PASS
Comparability | Paired exogenous inputs | 24 matched paths per scenario and nine policies | Ledger and sample function | PASS
Baseline | Existing decision function | Deterministic plus stronger comparisons | Evaluation tables | PASS
KPIs | Explicit costs and service | Separate event, unit and cycle measures | Methodology and ledger tests | PASS
Causality | Unknown future excluded | Changing future demand and delays preserved order prefixes across nine policies | test_information_boundary | PASS
Assumptions | Explicit synthetic inputs | Eleven scenarios and terminal credits described | Methodology | PASS
Adverse outcomes | Include losses | Capacity, surge, launch and intermittent risks reported | Evaluation and dashboard | PASS
Claims | No realized ROI | Static synthetic demonstration labeled at point of use | UI and browser tests | PASS

48 targeted Python tests passed including Phase 13, one warning. 15 Vitest tests passed. Desktop and mobile Playwright cases both recorded success. No skips reported in those groups. Next.js production build passed after network access for the existing Google font, including /impact. TypeScript, ESLint, Ruff and mypy passed. Full-suite coverage, remote CI and production load testing were not measured. No new security scan or external deployment. Prior security blockers remain.

Next validate on authorized historical sales with explicit censoring sensitivity, realistic inventory and supplier data, more independent windows, shared multi-item constraints and independently calibrated quantiles. The demonstration uses single-item simulations, a small refitted LightGBM and Phase 13 assessment over enumerated packs. It does not estimate actual ROI or validate the deployed champion.