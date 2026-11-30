# Data dictionary

**Status:** Phase 02 observation table.  
**Date:** 2026-11-30

The long-format table is written to Parquet after a profile filter, a wide-to-long melt, a calendar join, and a price join. Column meanings below are the ones the pipeline writes. They are not a claim about unpublished M5 statistics.

Raw files stay in the operator's data root and are not modified.

## Observation columns

| Column | Type | Nulls | Meaning |
|---|---|---|---|
| `item_id` | string | No | Product identifier. Profile filters use a bytewise sort of this value. |
| `dept_id` | string | No | Department from the sales file. |
| `cat_id` | string | No | Category from the sales file. |
| `store_id` | string | No | Store identifier. The prefix before `_` must match `state_id`. |
| `state_id` | string | No | State or region code from the sales file. |
| `d` | string | No | Source day id, such as `d_1`. |
| `date` | timestamp | No | Calendar date joined on `d`. Unmapped day ids fail ingestion. |
| `unit_sales` | integer | No on trainable output | Units sold. Zero stays zero. Negative values fail ingestion. A blank source cell is a gap, not a zero. |
| `wm_yr_wk` | integer | No | Week key from the calendar, used to join weekly price. |
| `weekday` | string | No | Weekday name from the calendar. |
| `month` | integer | No | Calendar month, 1 through 12. |
| `year` | integer | No | Calendar year. |
| `event_name_1` | string | Yes | First event name. Empty source cells become null. |
| `event_type_1` | string | Yes | First event type. Empty source cells become null. |
| `snap` | boolean | No | SNAP flag for the row's state (`snap_CA`, `snap_TX`, or `snap_WI`). |
| `sell_price` | float | Yes | Weekly price. A missing price week stays null. It is not stored as zero. Negative prices fail ingestion. |

Grain: one row per `item_id`, `store_id`, and `date`. Duplicate keys fail ingestion.

## Files written for a trainable version

| File | Contents |
|---|---|
| `processed/<version>/trainable.parquet` | Dates strictly before `holdout_start`. This is the only observation file training and replay open. |
| `processed/<version>/locked_holdout.parquet` | The last 28 distinct dates. Training and replay do not open this file. |
| `catalog/datasets.sqlite` | Version id, checksums, outcome, and the quality report. Gitignored. |

## Profiles

| Profile | Rule |
|---|---|
| `smoke` | Store `CA_1`, first 15 sorted `item_id` values present in that store. Every date for those series is kept. |
| `mvp` | Stores `CA_1` and `TX_2`, first 200 sorted item ids present in both. Fewer than 200 fails the run. |
| `extended` | Stores `CA_1`, `TX_2`, and `WI_1`, every item present in all three. |
| `full` | Every series in the sales file. |

## Outcomes

| Outcome | Training and replay |
|---|---|
| `PASS` | Allowed |
| `PASS_WITH_WARNINGS` | Allowed. Extreme sales above the configured threshold stay in the frame. |
| `FAIL` | Refused. Causes include schema gaps, negative sales, negative prices, duplicate keys, broken calendar order, and failed joins. |
| `QUARANTINED` | Refused. More than 5% of series have a missing day. |

## Synthetic fixture

`ml.ingestion.synthetic` writes a labeled synthetic smoke fixture: 15 items, store `CA_1`, 120 days starting 2011-01-29, one synthetic holiday, and one missing price week. Those dates imitate a calendar shape so tests can check joins. They are not measurements of the M5 files.

## Provenance fields

Each catalog report stores `source`, `license_note`, SHA-256 checksums of the three input files, `code_version`, `profile`, the threshold values that entered the idempotency key, row counts, null counts, duplicate counts, and the outcome. Those fields are computed during the run.
