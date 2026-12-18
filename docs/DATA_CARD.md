# Data card

**Date:** 2026-11-30  
**Dataset name in the catalog:** synthetic smoke  
**Version used for published metrics:** `b3e3c82959344c99`

## Motivation

The project needed a repeatable panel so ingestion, leakage checks, and chronological forecasts could be tested without downloading the M5 files. The Walmart M5 competition data remains the intended full dataset and is not in this workspace.

## Composition

Phase 02 built a synthetic wide file for store `CA_1`, state `CA`, and 15 items. The smoke profile requires those 15 items (`SMOKE_ITEM_LIMIT` in `ml/ingestion/profiles.py`). Sales include zeros. A missing price stays null. Raw bytes are unchanged after processing.

A second file, `tests/fixtures/ci/`, has items `FOODS_1_001` through `FOODS_1_015`, days `d_1` to `d_3`, and sell price 1.50. It is a CI fixture, not the catalog version above.

## Collection

Nothing was scraped or purchased. `write_synthetic_fixture` writes the smoke files. The license note on that generator is the synthetic license recorded by the ingestion pipeline. It is not the M5 competition license.

## Preprocessing

Ingestion validates columns, rejects negative sales, duplicate keys, a bad calendar join, and paths outside the data root. A passing version becomes the catalog row. Feature pipeline `phase03.1` builds direct rows at horizons 7, 14, and 28 using information available at the origin.

## Uses

Training, registry, serving, drift, and replay tests. Not for a staffing, ordering, or revenue decision outside this project.

## Distribution

The smoke version lives under the local data root, which git ignores. The CI fixture is committed because it is tiny and synthetic.

## Portfolio data inventory

The sales replay uses the Phase 12 generator with seed 19. It invents eight products across CA_1, CA_2 and TX_1 with 420 daily observations each, starting 2022-01-01. Store labels are identifiers only. The public JSON contains the display history, predictions, calibration radii and held-out outcomes. Regenerate from the [model card](MODEL_CARD.md). No customer identities or downloaded sales are needed.

Business Impact uses independent [simulated decision paths](business/INVENTORY_SIMULATION_METHODOLOGY.md). Each path separates sales from assumed lead time, shelf life, stock and costs. Neither public asset demonstrates actual operational performance. See [dataset authorization](data/M5_DATASET_GUIDE.md) before any separate historical work.
