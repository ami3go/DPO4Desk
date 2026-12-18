"""Validation helpers shared by backends and GUI-facing services."""

from __future__ import annotations

from .errors import InvalidConfigurationError

MIN_CHANNEL = 1
MAX_CHANNEL = 4
MIN_MEASUREMENT_SLOT = 1
MAX_MEASUREMENT_SLOT = 8


def normalize_channel(value: int | str) -> int:
    """Return a validated 1-based channel number."""

    if isinstance(value, bool):
        raise InvalidConfigurationError("Channel must be between 1 and 4.")
    try:
        channel = int(value)
    except (TypeError, ValueError) as exc:
        raise InvalidConfigurationError("Channel must be between 1 and 4.") from exc
    if channel < MIN_CHANNEL or channel > MAX_CHANNEL:
        raise InvalidConfigurationError("Channel must be between 1 and 4.")
    return channel


def normalize_measurement_slot(value: int | str) -> int:
    """Return a validated 1-based measurement slot."""

    if isinstance(value, bool):
        raise InvalidConfigurationError("Measurement slot must be between 1 and 8.")
    try:
        slot = int(value)
    except (TypeError, ValueError) as exc:
        raise InvalidConfigurationError("Measurement slot must be between 1 and 8.") from exc
    if slot < MIN_MEASUREMENT_SLOT or slot > MAX_MEASUREMENT_SLOT:
        raise InvalidConfigurationError("Measurement slot must be between 1 and 8.")
    return slot


def validate_point_count(points: int | None) -> int | None:
    """Validate an optional waveform point count."""

    if points is None:
        return None
    if isinstance(points, bool):
        raise InvalidConfigurationError("Point count must be a positive integer.")
    try:
        count = int(points)
    except (TypeError, ValueError) as exc:
        raise InvalidConfigurationError("Point count must be a positive integer.") from exc
    if count <= 0:
        raise InvalidConfigurationError("Point count must be a positive integer.")
    return count


def validate_timeout_ms(timeout_ms: int) -> int:
    """Validate a positive connection timeout in milliseconds."""

    if isinstance(timeout_ms, bool):
        raise InvalidConfigurationError("Timeout must be a positive integer of milliseconds.")
    try:
        timeout = int(timeout_ms)
    except (TypeError, ValueError) as exc:
        raise InvalidConfigurationError(
            "Timeout must be a positive integer of milliseconds."
        ) from exc
    if timeout <= 0:
        raise InvalidConfigurationError("Timeout must be a positive integer of milliseconds.")
    return timeout
