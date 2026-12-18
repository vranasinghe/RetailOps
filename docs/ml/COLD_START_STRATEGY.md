# Cold-start strategy

Use ml.forecasting.phase12.demand.fallback with the visible panel, a query containing item_id, store_id, cat_id and dept_id, and the last closed date. It returns a daily estimate, support count, policy and confidence, or insufficient_data with a null prediction. This offline policy does not automatically replace approved API responses.

Take at most the most recent 56 days and require 28 observations per peer series. Exclude the target pair. First use the same item across other stores, then department/store, category/store, department, category, store and finally all qualifying series. Average peer daily means equally. Confidence is low even if many peers exist. Do not infer similarity from a missing key.

During the last development window withhold a whole product, a whole store, a single pair or all but seven days of one pair. Evaluate each case independently. Use up to 24 sorted pairs, all 24 in the synthetic fixture. The short-history case deliberately excludes the incomplete target from pooling. Items are shared across all stores in the fixture, so three scenarios can yield identical results. A large new-product error is a release concern. The rate is constant across days and has no validated interval. Check the benchmark report before using it for orders.
