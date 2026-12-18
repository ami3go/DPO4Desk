"""GUI-facing instrument backend contract.

The contract intentionally contains application-level operations only. It does
not expose VISA sessions, arbitrary SCPI, or the concrete driver object.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from .models import (
    AcquisitionConfiguration,
    BackendCapabilities,
    ChannelConfiguration,
    DisplayConfiguration,
    EthernetProtocol,
    InstrumentIdentity,
    MathConfiguration,
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    SettingsRestoreResult,
    TriggerConfiguration,
    WaveformTrace,
)


@runtime_checkable
class ScopeBackend(Protocol):
    """Instrument operations consumed by DPO4Desk presentation code.

    ``list_resources`` and ``build_resource`` are connection-setup helpers that
    do not require a connected instrument. All other operations except
    ``disconnect`` require an active connection and raise
    ``NotConnectedError`` when called while disconnected.
    """

    @property
    def connected(self) -> bool: ...

    def list_resources(self) -> tuple[str, ...]: ...

    def build_resource(
        self,
        host: str,
        *,
        protocol: EthernetProtocol = EthernetProtocol.VXI11,
        port: int = 4000,
    ) -> str: ...

    def connect(
        self,
        resource_name: str,
        *,
        timeout_ms: int = 20_000,
    ) -> InstrumentIdentity: ...

    def disconnect(self) -> None: ...

    def query_identity(self) -> InstrumentIdentity: ...

    def capabilities(self) -> BackendCapabilities: ...

    def capture_screen_png(self) -> bytes: ...

    def acquisition_running(self) -> bool: ...

    def run_acquisition(self) -> None: ...

    def stop_acquisition(self) -> None: ...

    def single_acquisition(self) -> None: ...

    def continuous_acquisition(self) -> None: ...

    def force_trigger(self) -> None: ...

    def get_acquisition_setup(self) -> AcquisitionConfiguration: ...

    def configure_acquisition(self, configuration: AcquisitionConfiguration) -> None: ...

    def get_display_settings(self) -> DisplayConfiguration: ...

    def apply_display_settings(self, configuration: DisplayConfiguration) -> None: ...

    def clear_display_message(self) -> None: ...

    def save_screen_png(self, path: str | Path) -> Path: ...

    def save_waveforms_csv(self, path: str | Path) -> Path: ...

    def save_scope_settings(
        self,
        path: str | Path,
        *,
        overwrite: bool = False,
    ) -> Path: ...

    def apply_scope_settings(
        self,
        path: str | Path,
        *,
        wait_complete: bool = False,
    ) -> SettingsRestoreResult: ...

    def read_scope_setup_string(self) -> str: ...

    def get_channel_configuration(self, channel: int | str) -> ChannelConfiguration: ...

    def configure_channel(self, configuration: ChannelConfiguration) -> None: ...

    def get_channel_label(self, channel: int | str) -> str: ...

    def set_channel_label(self, channel: int | str, label: str) -> str: ...

    def get_math_configuration(self) -> MathConfiguration: ...

    def configure_math(self, configuration: MathConfiguration) -> None: ...

    def get_measurement_setup(self, slot: int | str) -> MeasurementSetup: ...

    def get_all_measurement_setups(self) -> tuple[MeasurementSetup, ...]: ...

    def configure_measurement(self, configuration: MeasurementConfiguration) -> None: ...

    def disable_measurement(self, slot: int | str) -> None: ...

    def disable_all_measurements(self) -> None: ...

    def read_measurement(self, slot: int | str) -> MeasurementReading: ...

    def get_trigger_state(self) -> str: ...

    def get_trigger_configuration(self) -> TriggerConfiguration: ...

    def configure_edge_trigger(
        self,
        *,
        source: str,
        slope: str,
        coupling: str,
        mode: str,
        level: float,
    ) -> None: ...

    def get_horizontal_position(self) -> float: ...

    def set_horizontal_position(self, position: float) -> None: ...

    def nudge_horizontal_position(self, delta: float) -> float: ...

    def get_horizontal_scale(self) -> float: ...

    def read_waveform(
        self,
        channel: int | str,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> WaveformTrace: ...

    def read_enabled_waveforms(
        self,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> tuple[WaveformTrace, ...]: ...
