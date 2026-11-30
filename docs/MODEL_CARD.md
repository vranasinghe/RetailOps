# Model card

**Date:** 2026-11-30  
**Model:** `retailops-demand` version 3  
**Family:** LightGBM  
**Run id:** `e86204daf5254ae7ab330be1bd766009`  
**Alias:** `champion` and, on this tracking store, also `challenger`  
**Approver recorded in Phase 04:** `phase04-local`

## Intended use

Daily product-store demand at horizons 7, 14, and 28 for the synthetic smoke panel. The serving path scores one origin at a time and records the champion version on each row.

## Out of scope

M5 leaderboard submission, price optimization, and any store that was not in the training panel. Cold-start items are not a separate model.

## Training data

Dataset version `b3e3c82959344c99`. Feature pipeline `phase03.1`. Selection used rolling-origin validation and did not read the locked window. The selected model was refit on the pre-holdout labels.

## Metrics

Copied from `docs/milestones/PHASE_03_REPORT.md`, which copied `models/phase03/metrics.json`.

Validation, mean across the selection folds, LightGBM: MAE 0.8337244348836594, RMSE 1.332009018053694, WAPE 0.22279742025442464, RMSSE 0.3665409167110161, bias 0.05433859188275501.

Holdout, 15 series, `n = 45`: MAE 0.5081829876002258, WAPE 0.13295485140703583. Holdout WAPE by horizon: 7-day 0.11890326830527932, 14-day 0.15452787519414565, 28-day 0.12348352863593738.

These numbers describe that synthetic run. They are not a production accuracy claim.

## Evaluation procedure

Candidates were naive, seasonal naive, LightGBM, and XGBoost. Selection minimized mean validation WAPE, then MAE. An equal score stays with the simpler baseline. Naive and seasonal naive were rejected by the registry gates. XGBoost version 4 passed and was not selected.

## Ethical and operational notes

A demand forecast can push an order quantity. Inventory without an on-hand quantity returns `insufficient_data` instead of a number. Synthetic inventory is labeled in the console. The model was not tested for disparate error across the M5 categories because the M5 files are absent.

## Lineage

Parent champion at publish time was `none`. The artifact checksum is required before load. A mismatch aborts the load.
