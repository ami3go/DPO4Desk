"""GUI-facing instrument backend contract.

The contract intentionally contains application-level operations only. It does
not expose VISA sessions, arbitrary SCPI, or the concrete driver object.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ScopeBackend(Protocol):
    """Minimal backend contract consumed by DPO4Desk presentation code."""

    @property
    def connected(self) -> bool: ...

    def connect(self, resource_name: str, *, timeout_ms: int = 20_000) -> str: ...

    def disconnect(self) -> None: ...

    def query_identity(self) -> str: ...

    def capture_screen_png(self) -> bytes: ...

    def read_waveform(self, channel: int, *, points: int | None = None) -> Any: ...
