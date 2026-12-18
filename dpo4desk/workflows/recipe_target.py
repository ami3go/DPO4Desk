"""Recipe-compatible facade over a typed ScopeBackend.

The A15 sequencer executes methods by public name. This facade exposes the
supported GUI-facing operations using those names while keeping all driver
access inside the backend adapter.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..backend import ScopeBackend


class BackendRecipeTarget:
    def __init__(self, backend: ScopeBackend) -> None:
        self._backend = backend

    def add_measurement(self, configuration: Any) -> None:
        self._backend.configure_measurement(configuration)

    def configure_measurement(self, configuration: Any) -> None:
        self._backend.configure_measurement(configuration)

    def configure_acquisition(self, configuration: Any) -> None:
        self._backend.configure_acquisition(configuration)

    def configure_channel(self, configuration: Any) -> None:
        self._backend.configure_channel(configuration)

    def configure_math(self, configuration: Any) -> None:
        self._backend.configure_math(configuration)

    def apply_display_settings(self, configuration: Any) -> None:
        self._backend.apply_display_settings(configuration)

    def read_measurement_value(self, slot: int | str) -> str:
        return self._backend.read_measurement(slot).raw_value

    def get_acquisition_state(self) -> bool:
        return self._backend.acquisition_running()

    def read_measurement_unit(self, slot: int | str) -> str | None:
        return self._backend.read_measurement(slot).unit

    def query_identity(self) -> str:
        return str(self._backend.query_identity())

    def read_screen_png(self) -> bytes:
        return self._backend.capture_screen_png()

    def save_image_path(self, path: str | Path) -> str:
        return str(self._backend.save_screen_png(path))

    def save_all_channels_to_single_csv(self, path: str | Path, **kwargs: Any) -> str:
        del kwargs
        return str(self._backend.save_waveforms_csv(path))

    def read_channel_waveform_data(self, channel: int | str, **kwargs: Any) -> Any:
        return self._backend.read_waveform(
            _channel_argument(channel),
            points=kwargs.get("point_count"),
            encoding=kwargs.get("encoding"),
            sample_width=kwargs.get("sample_width"),
        )

    def read_waveform(self, request: Any) -> Any:
        return self._backend.read_waveform(
            _channel_argument(request.source),
            points=request.point_count,
            encoding=request.encoding,
            sample_width=request.sample_width,
        )

    def read_enabled_waveforms(self, **kwargs: Any) -> dict[str, Any]:
        traces = self._backend.read_enabled_waveforms(
            points=kwargs.get("point_count"),
            encoding=kwargs.get("encoding"),
            sample_width=kwargs.get("sample_width"),
        )
        return {trace.source: trace for trace in traces}

    def force_trigger_event(self) -> None:
        self._backend.force_trigger()

    def save_scope_settings(
        self,
        file_name: str | Path | None = None,
        ask_before_overwrite: bool = True,
    ) -> str:
        if file_name is None:
            raise ValueError("file_name is required")
        return str(
            self._backend.save_scope_settings(
                file_name,
                overwrite=not bool(ask_before_overwrite),
            )
        )

    def apply_scope_settings(
        self,
        file_name: str | Path,
        *_args: Any,
        wait_complete: bool = False,
        **_kwargs: Any,
    ) -> Any:
        return self._backend.apply_scope_settings(
            file_name,
            wait_complete=wait_complete,
        )

    def get_record_length(self) -> int | None:
        return self._backend.get_acquisition_setup().record_length

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        attribute = getattr(self._backend, name, None)
        if attribute is None:
            raise AttributeError(name)
        return attribute


def _channel_argument(value: int | str) -> int | str:
    if isinstance(value, str):
        text = value.strip().upper()
        text = text.removeprefix("CH")
        try:
            return int(text)
        except ValueError:
            return value
    return value


__all__ = ["BackendRecipeTarget"]
