"""Phase 11 M5 checks and deterministic sampling before the wide-to-long join."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from ml.ingestion.m5 import M5Files

LIMITS = {"smoke": 30, "small": 300, "medium": 3000, "full": 30490}
KEY = ["item_id", "store_id"]
METHOD = "first-56-days-strata-v1"


def inspect_sales(files: M5Files, holdout: int) -> pd.DataFrame:
    """Check all rows in bounded chunks. Only the first eight weeks inform strata."""
    if files.variant.last_day - holdout < 56:
        raise ValueError("sampling history would enter the holdout")
    parts = []
    for chunk in pd.read_csv(files.sales, chunksize=512):
        cols = ["cat_id", "dept_id", *KEY, "state_id", "id"]
        if "id" not in chunk:
            raise ValueError("missing sales id column")
        ids = chunk[cols].astype("string")
        if ids.isna().any().any():
            raise ValueError("missing sales identifier")
        if not (
            ids.store_id.str.fullmatch(r"CA_[1-4]|TX_[1-3]|WI_[1-3]")
            & ids.store_id.str[:2].eq(ids.state_id)
            & ids.item_id.str.fullmatch(r"(?:FOODS_[1-3]|HOUSEHOLD_[12]|HOBBIES_[12])_\d{3}")
            & ids.item_id.str[:-4].eq(ids.dept_id)
            & ids.dept_id.str[:-2].eq(ids.cat_id)
            & ids.id.eq(ids.item_id + "_" + ids.store_id + "_" + files.variant.name)
        ).all():
            raise ValueError("invalid item, department, store or series identifier")
        units = chunk.filter(regex=r"^d_\d+$").to_numpy(dtype=float)
        if not np.isfinite(units).all() or (units < 0).any() or (units % 1).any():
            raise ValueError("sales must be finite nonnegative integers")
        ids["band"] = np.digitize((units[:, :56] > 0).sum(axis=1), [1, 14, 42])
        parts.append(ids)
    panel = pd.concat(parts, ignore_index=True)
    if panel.duplicated(KEY).any():
        raise ValueError("duplicate sales series")
    return panel


def choose(panel: pd.DataFrame, profile: str) -> pd.DataFrame:
    """Round-robin over strata. Interleave stores before repeating a department."""
    n = LIMITS[profile]
    if len(panel) < n or (profile == "full" and len(panel) != n):
        raise ValueError(f"{profile} requires {n} series, found {len(panel)}")
    if profile == "full":
        return panel.sort_values(KEY)
    ranked = panel.assign(
        digest=panel.id.map(lambda key: hashlib.sha256(key.encode()).hexdigest())
    ).sort_values("digest")
    ranked["rank"] = ranked.groupby(["store_id", "cat_id", "dept_id", "band"]).cumcount()
    ranked = ranked.sort_values(["rank", "digest"])
    ranked["turn"] = ranked.groupby("store_id").cumcount()
    return ranked.sort_values(["turn", "digest"]).head(n)[panel.columns].sort_values(KEY)


def check_prices(files: M5Files, panel: pd.DataFrame) -> None:
    """Use a dense boolean week index instead of expanding sales to daily rows."""
    calendar = pd.read_csv(files.calendar).set_index("d")
    if not calendar[["snap_CA", "snap_TX", "snap_WI"]].isin([0, 1]).all().all():
        raise ValueError("invalid SNAP flag")
    if not pd.api.types.is_integer_dtype(calendar.wm_yr_wk) or (calendar.wm_yr_wk <= 0).any():
        raise ValueError("invalid retail week")
    weeks = pd.Index(calendar.wm_yr_wk.unique())
    if weeks.hasnans:
        raise ValueError("missing calendar week")
    keys = pd.MultiIndex.from_frame(panel[KEY])
    seen = np.zeros((len(keys), len(weeks)), dtype=bool)
    for prices in pd.read_csv(files.prices, chunksize=100_000):
        values = prices.sell_price.to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError("prices must be finite and positive")
        i = keys.get_indexer(pd.MultiIndex.from_frame(prices[KEY]))
        j = weeks.get_indexer(prices.wm_yr_wk)
        if (i < 0).any() or (j < 0).any():
            raise ValueError("unknown price series or week")
        if seen[i, j].any() or prices.duplicated([*KEY, "wm_yr_wk"]).any():
            raise ValueError("duplicate weekly price")
        seen[i, j] = True
    # No price before launch is legitimate. Positive sales require a matching price.
    days = [f"d_{day}" for day in range(1, files.variant.last_day + 1)]
    week_idx = weeks.get_indexer(calendar.loc[days, "wm_yr_wk"])
    for chunk in pd.read_csv(files.sales, chunksize=512):
        rows = keys.get_indexer(pd.MultiIndex.from_frame(chunk[KEY]))
        if ((chunk[days].to_numpy() > 0) & ~seen[np.ix_(rows, week_idx)]).any():
            raise ValueError("missing price for positive sales")


def extract(source: Path, selected: pd.DataFrame, destination: Path) -> None:
    """Write the exact selected wide rows to private staging."""
    first = True
    for chunk in pd.read_csv(source, chunksize=512):
        subset = chunk[chunk.id.isin(selected.id)]
        if not subset.empty:
            subset.to_csv(destination, mode="x" if first else "a", index=False, header=first)
            first = False
