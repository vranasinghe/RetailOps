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
