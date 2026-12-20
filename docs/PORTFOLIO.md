# RetailOps AI portfolio

## Short description

RetailOps AI helps a retail planner compare expected demand with inventory decisions. The local demo lets a reviewer inspect forecast errors, compare stockout and holding costs, and follow an approved model through deployment and rollback. All published business results are simulations.

## Technical description

Python 3.12, FastAPI and SQLAlchemy serve a Next.js console. Chronological forecasting uses shifted features, benchmarks and MLflow tracking. Prefect coordinates training and monitoring. A durable forecast queue separates request handling from batch inference. The replenishment engine evaluates feasible orders under budget, supplier and shelf-life constraints. Docker Compose supports local services, Prometheus and Grafana.

[Architecture](diagrams/IMPLEMENTED.md) · [Case study](PORTFOLIO_CASE_STUDY.md) · [Demo](DEMO_SCRIPT.md) · [Limitations](LIMITATIONS.md)

## Resume bullets

- Built an interactive sales replay for 24 synthetic product-store series with historical observations, point forecasts, empirical intervals and held-out outcomes.
- Compared nine inventory policies in 2,376 matched synthetic runs across 11 scenarios and reported paired bootstrap intervals and adverse outcomes.
- Reduced compressed Docker API layer bytes by 52.2% in a controlled [image comparison](milestones/PHASE_16_REPORT.md).
- Exercised MLflow promotion and rollback through the local API, checking alias, cached model, prediction consistency and audit history in a [timed drill](milestones/PHASE_17_REPORT.md).

## Interview preparation

- Why can a lower WAPE increase replenishment cost? Discuss asymmetric shortages, shelf life and lead-time risk.
- What protects the holdout? Show split boundaries, immutable source fingerprints and future-mutation tests.
- What does a 0.724-second rollback measure? It includes local verification on a shared artifact. It excludes cross-host propagation and rebuilding the environment.
- Why did the baseline matter? Changing from fixed lead coverage to a probabilistic policy reduced the simulated advantage from 36.95% to 1.45%.
- What would precede a pilot? Establish sales censoring assumptions, clear security gates, validate suppliers, rehearse isolated restores and collect prospective outcomes.

## Captures from Playwright

[Sales replay on desktop](portfolio/screenshots/replay-desktop.png) and [mobile](portfolio/screenshots/replay-mobile.png). [Policy comparison on desktop](portfolio/screenshots/impact-desktop.png) and [mobile](portfolio/screenshots/impact-mobile.png). Other unversioned screenshots in that directory are historical. No portfolio website was published.