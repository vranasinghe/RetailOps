# Five-minute local walkthrough

Use the README visitor setup on a fresh database. No private data or active model is required. If a service is unavailable, use the [captures](PORTFOLIO.md) and identify them as recorded examples.

1. **0:00–0:40** Sign in as visitor. Show the read-only banner and explain the difference between API state and synthetic examples. An unconfigured registry has no champion.
2. **0:40–2:00** Open Sales replay. Choose FOODS_1_003, TX_1 and 28 days. Read the origin and compare 252 predicted units with 240 withheld synthetic units. Inspect the daily bounds and change the history start date. Explain that the estimator repeats the prior week.
3. **2:00–3:20** Open Business Impact. In Normal compare holding cost and fill rate. Switch the comparator to Probabilistic and select Demand surge. Explain why the proposed method can cost more.
4. **3:20–4:20** Show the registry, pipeline and monitoring views. Missing observations cannot establish forecast quality. Use the recorded rollback evidence in Phase 17. Do not activate a model during the public walkthrough.
5. **4:20–5:00** Open the case study. Identify the remaining data, release and cloud gates. Sign out.

For maintainers, run the portfolio Playwright test in apps/web with RETAILOPS_CAPTURE=1 to refresh the four screenshots. It signs in to a disposable synthetic API as a test administrator. It does not grant the visitor administrator privileges.