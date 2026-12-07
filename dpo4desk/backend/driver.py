"""Adapter from the supported dpo4000-utils public API to the GUI contract.

All driver imports are lazy and confined to this module so the GUI can start
in design/test environments without an installed VISA runtime. The adapter
never returns the underlying PyVISA resource or concrete driver instance.
"""

from __future__ import annotations

from typing import Any


class DriverUnavailableError(RuntimeError):
    """Raised when the separately installed instrument driver is unavailable."""


class TektronixDriverBackend:
    """Safe GUI-facing facade over the public DPO4000Scope driver API."""

    def __init__(self) -> None:
        self._scope: Any | None = None

    @property
    def connected(self) -> bool:
        return self._scope is not None

    def connect(self, resource_name: str, *, timeout_ms: int = 20_000) -> str:
        if self.connected:
            raise RuntimeError("Backend is already connected")
        try:
            from dpo4000_utils import DPO4000Scope
        except ImportError as exc:
            raise DriverUnavailableError(
                "The dpo4000-utils driver is not installed. Install DPO4Desk with "
                "the driver extra."
            ) from exc

        scope = DPO4000Scope(
            resource_name=resource_name,
            auto_connect=False,
            timeout_ms=timeout_ms,
            read_termination="\n",
            write_termination="\n",
        )
        try:
            scope.connect()
            identity = scope.query_identity()
        except BaseException:
            try:
                scope.disconnect()
            except Exception:
                pass
            raise
        self._scope = scope
        return identity

    def disconnect(self) -> None:
        scope, self._scope = self._scope, None
        if scope is not None:
            scope.disconnect()

    def query_identity(self) -> str:
        return self._require_scope().query_identity()

    def capture_screen_png(self) -> bytes:
        scope = self._require_scope()
        capture = getattr(scope, "capture_screen_png", None)
        if not callable(capture):
            raise NotImplementedError(
                "The installed driver version does not expose capture_screen_png()."
            )
        payload = capture()
        if not isinstance(payload, bytes):
            raise TypeError("Driver screen capture must return PNG bytes")
        return payload

    def read_waveform(self, channel: int, *, points: int | None = None) -> Any:
        scope = self._require_scope()
        reader = getattr(scope, "read_channel_waveform_data", None)
        if not callable(reader):
            raise NotImplementedError(
                "The installed driver version does not expose read_channel_waveform_data()."
            )
        kwargs = {} if points is None else {"points": points}
        return reader(channel, **kwargs)

    def _require_scope(self) -> Any:
        if self._scope is None:
            raise RuntimeError("Oscilloscope is not connected")
        return self._scope
