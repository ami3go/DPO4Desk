"""GUI-owned, framework-neutral application workflows."""

from .measurement_logging import (
    MEASUREMENT_SLOTS,
    MeasurementLogResult,
    append_measurement_row,
    normalize_measurement_slots,
)
from .trend import (
    DEFAULT_RENDER_POINTS,
    DEFAULT_TREND_CAPACITY,
    MAX_TREND_CAPACITY,
    MAX_TREND_SERIES,
    MeasurementTrendModel,
    TrendSample,
    TrendSnapshot,
    TrendValidationError,
    decimate_minmax,
)

__all__ = [
    "DEFAULT_RENDER_POINTS",
    "DEFAULT_TREND_CAPACITY",
    "MAX_TREND_CAPACITY",
    "MAX_TREND_SERIES",
    "MEASUREMENT_SLOTS",
    "MeasurementLogResult",
    "MeasurementTrendModel",
    "TrendSample",
    "TrendSnapshot",
    "TrendValidationError",
    "append_measurement_row",
    "decimate_minmax",
    "normalize_measurement_slots",
]
