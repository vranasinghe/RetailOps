"""Deterministic item and store selection for the four dataset profiles."""

from __future__ import annotations

import pandas as pd


class ProfileSelectionError(ValueError):
    """The profile's documented item intersection is smaller than required."""

    def __init__(self, profile: str, requested: int, found: int) -> None:
        self.profile = profile
        self.requested = requested
        self.found = found
        super().__init__(
            f"profile {profile} requires {requested} qualifying item ids and found {found}"
        )


SMOKE_STORES = ("CA_1",)
MVP_STORES = ("CA_1", "TX_2")
EXTENDED_STORES = ("CA_1", "TX_2", "WI_1")
SMOKE_ITEM_LIMIT = 15
MVP_ITEM_LIMIT = 200


# Changing how series are chosen changes this label, and so every dataset identity.
SELECTION_VERSION = "sorted-item-id-v1"
PROFILES = ("smoke", "mvp", "extended", "full")


def profile_definition(profile: str) -> dict[str, object]:
    """The selection rule for a profile, read at call time. It is part of dataset identity.

    Items are chosen by sorted item_id among items present in every profile store.
    No sales value is read, so holdout targets cannot change the selection.
    """
    if profile not in PROFILES:
        raise ProfileSelectionError(profile, 0, 0)
    stores = profile_stores(profile)
    limits = {"smoke": SMOKE_ITEM_LIMIT, "mvp": MVP_ITEM_LIMIT}
    return {
        "name": profile,
        "stores": list(stores) if stores is not None else None,
        "item_limit": limits.get(profile),
        "selection_version": SELECTION_VERSION,
    }


def profile_stores(profile: str) -> tuple[str, ...] | None:
    """Stores a profile reads. None means every store."""
    if profile == "smoke":
        return SMOKE_STORES
    if profile == "mvp":
        return MVP_STORES
    if profile == "extended":
        return EXTENDED_STORES
    return None


def select_sales(wide: pd.DataFrame, profile: str) -> pd.DataFrame:
    """Keep whole series. Never drop individual days to shrink a profile."""
    if profile == "full":
        return wide.sort_values(["item_id", "store_id"]).reset_index(drop=True)
    if profile == "smoke":
        stores: tuple[str, ...] = SMOKE_STORES
        item_limit: int | None = SMOKE_ITEM_LIMIT
    elif profile == "mvp":
        stores = MVP_STORES
        item_limit = MVP_ITEM_LIMIT
    elif profile == "extended":
        stores = EXTENDED_STORES
        item_limit = None
    else:
        raise ProfileSelectionError(profile, 0, 0)

    in_stores = wide.loc[wide["store_id"].isin(stores)]
    present = in_stores.groupby("item_id", sort=False)["store_id"].nunique()
    eligible = sorted(str(item_id) for item_id, count in present.items() if count == len(stores))
    requested = item_limit if item_limit is not None else 1
    if item_limit is None and len(eligible) == 0:
        raise ProfileSelectionError(profile, requested, 0)
    if item_limit is not None and len(eligible) < item_limit:
        raise ProfileSelectionError(profile, item_limit, len(eligible))
    chosen = eligible if item_limit is None else eligible[:item_limit]
    filtered = wide.loc[wide["store_id"].isin(stores) & wide["item_id"].isin(chosen)]
    return filtered.sort_values(["item_id", "store_id"]).reset_index(drop=True)
