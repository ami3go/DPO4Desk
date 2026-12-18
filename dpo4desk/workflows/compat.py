"""Small compatibility helpers for ported GUI-owned workflows."""

from __future__ import annotations

from ..backend import ConnectionFailedError, NotConnectedError

MEASUREMENT_SLOTS = tuple(range(1, 9))


def is_transport_error(error: BaseException) -> bool:
    return isinstance(error, (ConnectionFailedError, NotConnectedError))


__all__ = ["MEASUREMENT_SLOTS", "is_transport_error"]
