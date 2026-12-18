"""Read-only acquisition context for exports and evidence."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from typing import Any

from ..backend import ConnectionFailedError, NotConnectedError, ScopeBackend

ACQUISITION_CONTEXT_VERSION = 1


def _numeric(value: Any) -> float | None:
    tokens = str(value or "").strip().split()
    if not tokens:
        return None
    try:
        number = float(tokens[-1])
    except ValueError:
        return None
    if not math.isfinite(number) or abs(number) >= 9.9e37:
        return None
    return number


def _read(name: str, reader: Callable[[], Any], errors: dict[str, str]) -> Any:
    try:
        return reader()
    except (ConnectionFailedError, NotConnectedError):
        raise
    except Exception as exc:  # noqa: BLE001 - optional readback failures are recorded.
        errors[name] = f"{type(exc).__name__}: {exc}"
        return None


def _finite(name: str, value: Any, errors: dict[str, str]) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        errors[name] = f"non-numeric readback {value!r}"
        return None
    if not math.isfinite(number):
        errors[name] = f"non-finite readback {value!r}"
        return None
    return number


def _measurements(backend: ScopeBackend, errors: dict[str, str]) -> list[dict[str, Any]]:
    setups = _read("measurements", backend.get_all_measurement_setups, errors)
    if not isinstance(setups, tuple):
        return []
    items: list[dict[str, Any]] = []
    for setup in setups:
        data = asdict(setup) if is_dataclass(setup) and not isinstance(setup, type) else dict(setup)
        if not bool(data.get("enabled", False)):
            continue
        items.append(
            {
                "slot": int(data.get("slot", 0)),
                "type": str(data.get("measurement_type", "")),
                "source1": str(data.get("source1", "")),
                "source2": str(data.get("source2", "") or ""),
                "value_text": str(data.get("value", "") or ""),
                "value": _numeric(data.get("value")),
                "unit": None,
            }
        )
    return items


def read_acquisition_context(
    backend: ScopeBackend,
    *,
    include_measurements: bool = True,
) -> dict[str, Any]:
    """Return a JSON-compatible snapshot of acquisition settings and measurements."""

    errors: dict[str, str] = {}
    acquisition = _read("acquisition", backend.get_acquisition_setup, errors)
    context: dict[str, Any] = {
        "version": ACQUISITION_CONTEXT_VERSION,
        "acquisition": (
            asdict(acquisition)
            if is_dataclass(acquisition) and not isinstance(acquisition, type)
            else {}
        ),
        "horizontal_scale_s_per_div": _finite(
            "horizontal_scale",
            _read("horizontal_scale", backend.get_horizontal_scale, errors),
            errors,
        ),
        "horizontal_position": _finite(
            "horizontal_position",
            _read("horizontal_position", backend.get_horizontal_position, errors),
            errors,
        ),
        "record_length": (
            getattr(acquisition, "record_length", None) if acquisition is not None else None
        ),
    }
    if include_measurements:
        context["measurements"] = _measurements(backend, errors)
    context["errors"] = errors
    return context


__all__ = ["ACQUISITION_CONTEXT_VERSION", "read_acquisition_context"]
