# Portfolio text for venuja.online

**Status:** Prepared in this repository. Not published. The portfolio site was not modified.

## Title

RetailOps AI

## Subtitle

End-to-End Retail Demand Forecasting & MLOps Platform

## Description

A local machine-learning platform for daily product demand and inventory decision support. It versions a synthetic retail panel, trains naive, seasonal naive, LightGBM, and XGBoost models with chronological evaluation, tracks runs in MLflow, and keeps human approval in front of the champion alias. Prefect runs the lifecycle and fails closed when a step would move that alias without the API. The console reads the live API, including drift, replay, and empty states. A read-only demonstration mode can issue a viewer session and reject changes.

The published holdout is the synthetic smoke dataset, not the M5 competition. Phase 03 recorded holdout WAPE 0.13295485140703583 on 15 series and three horizons. Champion version 3 is LightGBM. This description does not claim a production deployment or a business result.

## Assets in this repository

| Asset | File |
|---|---|
| Graphic mark | `docs/portfolio/thumbnail.svg` |
| Screenshots | `docs/portfolio/screenshots/` from the Phase 10 console on ports 3022 and 8022 |
| Architecture | `docs/diagrams/IMPLEMENTED.md` |
| Case study | `docs/PORTFOLIO_CASE_STUDY.md` |
| Narration | `docs/DEMO_SCRIPT.md` |

Screenshots are captures of the running console or are absent. They are not concept mockups. If a capture is missing, the Phase 10 report says so.
