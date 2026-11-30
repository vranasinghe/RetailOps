"""Direct demand forecasting for a versioned RetailOps dataset."""

__all__ = ["STRATEGY"]

STRATEGY = (
    "Each supervised row is one series, one origin date T, and one horizon h. "
    "The target is unit sales on T+h. Lag and rolling features use unit sales on "
    "dates at or before T, and each rolling window ends on T. Calendar, event, "
    "and SNAP fields belong to the target date. price_at_origin is the selling "
    "price on T. Horizons 7, 14, and 28 share one model through the horizon "
    "feature. Forecasts do not read unit sales after T."
)
