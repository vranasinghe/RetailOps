# Feature availability · phase12.1

The offline benchmark reuses the Phase 03 direct rows. Its expanded schema is isolated from the existing serving signature. See ml/forecasting/phase12/design.py and tests/test_phase12.py.

Input | Definition | Availability at origin T
---|---|---
Lag 1, 7, 14, 28 | Units at T, T−6, T−13, T−27 | Requires closed sales through T
Rolling mean and standard deviation | Last 7, 14, 28 observations including T, population standard deviation | Per item and store
Extremes and trend | 28-day min and max, last seven-day mean minus preceding seven-day mean | Historical only
Sparsity | Proportion zero over 28 days and days since last sale | Missing elapsed time until first sale
Product and store histories | 28-day rolling means of daily cross-sectional mean units by item or store | Requires synchronized daily close across stores
Identity | Item, store, department, category, state | Sorted mappings fit within visible history, persisted per fit
Price | Origin, previous day, trailing mean over available prices in 28 days, day change, ratio to trailing mean and below-mean flag | No future realized price. Below-mean is a price comparison, never a promotion label
Calendar | Horizon, weekday, day of month, month, ISO week, quarter, weekend | Deterministic from target date
Events | First event presence, national/religious event flag, state SNAP and calendar availability | Only scheduled inputs assumed known. Synthetic marks its own event type. No point-in-time release feed is available

A training row uses only predictors at its own origin and its target must have matured by the fold cutoff. The panel must be balanced and daily. The augmented feature set is evaluated jointly by both global tree models. No individual feature is claimed to add value without an ablation study. Unknown calendar rows have availability zero and missing event values. Late sales, retroactive changes and unannounced promotions require a separate as-of feed.

The regression suite mutates all future sales and prices, compares the feature matrices and checks that labels change. It also compares inference without target values against the labeled design. The offline native replay checks the saved category maps. The legacy API retains its existing feature list.
