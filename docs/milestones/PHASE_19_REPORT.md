# Phase 19 — Portfolio and documentation

Branch `codex/phase-19-portfolio` · implementation `477b43ad901e0f1260afa553fc62c80b50277ff6`

Objective — make the local application demonstrable and its evidence reproducible without M5. Local synthetic scope implemented. Checklist score 87.5/100 (seven of eight gates fully verified within the reviewed scope, partial gate earns zero). Production approval remains blocked.

## Acceptance evidence

| Requirement | Expected behavior | Observed result | Evidence | Status |
|---|---|---|---|---|
| Documented features exist | Trace every claim to code | Current portfolio journeys checked, historical material not exhaustively audited | [Review](../portfolio/ARCHITECTURE_REVIEW.md) | Partial |
| Installation | Install dependencies and start a local database | Frozen sync audited 273 packages, isolated npm ci installed 516, fresh SQLite migration, liveness and demo login returned 200, viewer identity checked | [Quickstart](../../README.md) and local smoke run | Pass |
| API accuracy | Match runtime schema | 46 described operations, session and CSRF contracts, configured 422 and offline 503 checked | [Tests](../../tests/test_phase19.py) | Pass |
| Critical journeys | Desktop and mobile flows work | 8/8 Playwright checks including keyboard navigation, comparison, approval and replay | [Journeys](../../apps/web/e2e/journeys.spec.ts) | Pass |
| Maintainability | Build and static checks succeed | Ruff lint and format, mypy, ESLint, Next build with 15 static pages passed | [Testing](../TESTING_STRATEGY.md) | Pass |
| Reproducibility | Generate identical replay with withheld outcomes | Seed 19, 24 series, 392 training days and 28 withheld, mutation check passed | [Generator](../../scripts/portfolio19.py) | Pass |
| Screenshots | Actual application views | Four browser captures at 1280 and 390 pixels with test admin access | [Capture tests](../../apps/web/e2e/portfolio.spec.ts) | Pass |
| Supported claims | Distinguish synthetic and measured results | Current case study includes comparator sensitivity and limitations | [Case study](../PORTFOLIO_CASE_STUDY.md) | Pass |

## Changes

Added a filterable sales replay with an accessible daily table and nominal 80% intervals, generated OpenAPI snapshot, contract and registry failure tests, architecture review, ADR, contribution and security guidance, changelog and screenshots. Updated the dashboard, refresh behavior, dataset cache keys, provenance, forecast chart, API descriptions, environment example, cards, diagrams, runbooks and demo. Live forecasts show point estimates only.

## Verification and limits

The broad local Python run excluding real_m5 produced 399 passes, one skip, two deselections and 86 warnings. Five new Phase 19 tests passed separately. Focused runs overlap. The broad run began before the final edits and included earlier local work. These results do not certify a clean checkout. Web unit tests passed 15/15. Windows browser test service cleanup required manual shutdown after successful assertions.

Combined statement coverage across local runs is indicative. API coverage reached 89%, overall API, ML and pipeline coverage 87%, and selected replenishment, deployment, model gates and registry logic 96% (27 missed of 648). Registry reached 92%. Remaining gaps include malformed inputs, search limits and concurrent alias changes. Local secret scanning found no high-confidence matches. Prior security findings remain open. npm warned about ESLint 9 support.

Phase 12 synthetic holdout MAE was 1.736 and WAPE 41.47% across 672 points. Within the 2,376-run Phase 18 study, normal-demand cost fell 36.95% against deterministic ordering and 1.45% against the stronger probabilistic comparator across 24 paired paths. Surge cost rose 1.98% against the stronger comparator. No realized savings or M5 performance can be inferred.

## Remaining work

Repeat the suite in clean CI, audit historical claims, address Phase 15 security findings and verify licensing before publication. Run governed real M5 ingestion, backtesting and calibration once available. Deployment and operational validation remain separate. No public release, cloud deployment or merge was performed.
