# Phase 11 data dictionary

Field | Meaning | Validation and availability
---|---|---
id | Item, store and variant suffix | Consistent with sales file and component IDs
item_id, dept_id, cat_id | Product hierarchy | M5 department and category must agree with product ID
store_id, state_id | Physical location | CA_1–4, TX_1–3, WI_1–3 and matching state
d_1 … d_N | Daily units from 2011-01-29 | Finite nonnegative integers, contiguous day labels
d, date | Calendar join key and ISO day | Unique mapping checked against chronology
wm_yr_wk | Retail week | Links calendar to weekly price
sell_price | Weekly selling price | Finite positive, unique per item/store/week. Missing allowed on zero-sales days. Forecast uses origin price only
event_name_1, event_type_1 | Calendar event | Blank allowed. Historical evaluation assumes scheduled events known at origin. Unannounced promotions are excluded by assumption, release timestamps unavailable
snap_CA, snap_TX, snap_WI | State program indicators | State-specific target calendar feature, assumed scheduled in advance
unit_sales | Long-format observed units | Historical input only through origin. Last configured holdout_days reserved (default 28)
panel_profile, source_series, source_observations | Requested scope and original dimensions | Top level of validation.json
original_sha256, config_sha256 | Byte hashes of original inputs and configuration | Recompute before comparisons
extract | Catalog ingestion report | Source, version, outcome, reasons, warnings, series_count, row_count, training_row_count, locked_row_count, file hashes and provenance
training.json | Generated training parameters | Pinned version and expected_source override the synthetic template identity
model/metrics.json | Validation and holdout results | Generated only by evaluation. Interpret together with dataset identity

The forecast trainer builds direct rows for 7, 14 and 28 days. Origin-inclusive lags and rolling features precede each target. No recursive demand feedback or external scaler is introduced. Serving beyond available calendar history still requires a future calendar feed.
