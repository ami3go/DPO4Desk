"""GUI-facing data models for the DPO4Desk backend contract.

These types are owned by DPO4Desk. They deliberately mirror only the data the
GUI needs, not the concrete driver classes, and they contain no PyVISA or SCPI
semantics.
"""

from __future__ import annotations

from array import array
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path


@dataclass(frozen=True, slots=True)
class InstrumentIdentity:
    """Identity returned by an instrument backend.

    ``raw`` is always the unmodified instrument response. Optional parsed
    fields stay ``None`` when the backend cannot safely determine them.
    """

    raw: str
    manufacturer: str | None = None
    model: str | None = None
    serial: str | None = None
    firmware: str | None = None

    def __str__(self) -> str:
        return self.raw


@dataclass(frozen=True, slots=True)
class BackendCapabilities:
    """Capabilities advertised by a backend for the connected instrument."""

    name: str
    model: str | None
    is_simulated: bool
    channels: tuple[int, ...]
    supports_screen_capture: bool
    supports_waveform_read: bool
    supports_enabled_waveforms: bool
    supports_acquisition_control: bool
    supports_acquisition_setup: bool
    supports_display_settings: bool
    supports_file_export: bool
    supports_settings_files: bool
    supports_scope_setup_readback: bool
    supports_channel_configuration: bool
    supports_math_configuration: bool
    supports_measurements: bool
    supports_trigger: bool
    supports_horizontal_position: bool
    supports_horizontal_scale: bool
    supports_decoded_bus_events: bool


class EthernetProtocol(str, Enum):
    """Supported Ethernet resource forms for connection setup."""

    VXI11 = "vxi11"
    SOCKET = "socket"


@dataclass(frozen=True, slots=True)
class ChannelConfiguration:
    """GUI-facing channel configuration for one CH1..CH4 input.

    Optional fields are ``None`` when an operation should skip that setting
    during a write, or when a readback could not supply a valid value.
    """

    channel: int
    display: bool | None = None
    scale: float | None = None
    position: float | None = None
    offset: float | None = None
    coupling: str | None = None
    bandwidth: str | None = None
    invert: bool | None = None
    probe_gain: float | None = None


@dataclass(frozen=True, slots=True)
class MathConfiguration:
    """GUI-facing MATH waveform configuration."""

    display: bool | None = None
    define: str | None = None
    scale: float | None = None
    position: float | None = None


@dataclass(frozen=True, slots=True)
class MeasurementConfiguration:
    """Configuration for one MEAS1..MEAS8 slot."""

    slot: int
    measurement_type: str
    source1: str = "CH1"
    source2: str | None = None


@dataclass(frozen=True, slots=True)
class MeasurementSetup:
    """Readback state of one measurement slot."""

    slot: int
    enabled: bool
    measurement_type: str
    source1: str
    source2: str | None
    value: str | None


@dataclass(frozen=True, slots=True)
class MeasurementReading:
    """One measurement value read from a slot."""

    slot: int
    raw_value: str
    value: float | None
    unit: str | None = None
    acquired_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class TriggerConfiguration:
    """Readback of the A-trigger configuration.

    Only the edge-trigger fields are elevated to typed attributes today. Other
    trigger types may return only ``trigger_type`` with the remaining fields
    unset.
    """

    trigger_type: str
    mode: str | None = None
    source: str | None = None
    slope: str | None = None
    coupling: str | None = None
    level: float | None = None
    raw_level: str | None = None


@dataclass(frozen=True, slots=True)
class AcquisitionConfiguration:
    """Acquisition mode, averaging and record-length setup."""

    mode: str | None = None
    average_count: int | None = None
    record_length: int | None = None


@dataclass(frozen=True, slots=True)
class DisplayConfiguration:
    """Display intensity, persistence and screen-message settings."""

    backlight: str | None = None
    waveform: str | None = None
    graticule: str | None = None
    persistence: str | None = None
    message_text: str | None = None
    message_state: bool | None = None


@dataclass(frozen=True, slots=True)
class SettingsRestoreResult:
    """Metadata from a successfully applied scope setup file."""

    instrument: str | None = None
    schema_version: int | None = None
    source_path: Path | None = None


@dataclass(frozen=True, slots=True)
class WaveformPreamble:
    """Scaling metadata for one transferred waveform record."""

    byte_width: int
    encoding: str
    binary_format: str
    byte_order: str
    record_point_count: int
    point_format: str
    x_unit: str
    x_increment: float
    x_zero: float
    point_offset: float
    y_unit: str
    y_multiplier: float
    y_offset: float
    y_zero: float


@dataclass(frozen=True, slots=True)
class WaveformTrace:
    """One waveform record in driver-neutral form.

    ``samples`` contains raw instrument sample values. Use ``time_at`` and
    ``voltage_at`` for scaled coordinates; the conversion uses the preamble
    exactly as supplied by the backend.
    """

    source: str
    label: str
    start_index: int
    stop_index: int
    requested_encoding: str
    preamble: WaveformPreamble
    samples: array
    acquired_at: datetime

    @property
    def sample_count(self) -> int:
        return len(self.samples)

    @property
    def display_name(self) -> str:
        label = self.label.strip()
        if not label or label.upper() == self.source.upper():
            return self.source
        return f"{self.source} {label}"

    def _validate_index(self, index: int) -> int:
        value = int(index)
        if value < 0 or value >= self.sample_count:
            raise IndexError(f"Waveform sample index {value} is out of range.")
        return value

    def time_at(self, index: int) -> float:
        value = self._validate_index(index)
        return self.preamble.x_zero + self.preamble.x_increment * (
            value - self.preamble.point_offset
        )

    def voltage_at(self, index: int) -> float:
        value = self._validate_index(index)
        raw = self.samples[value]
        return (raw - self.preamble.y_offset) * self.preamble.y_multiplier + self.preamble.y_zero

    def iter_times(self) -> Iterator[float]:
        for index in range(self.sample_count):
            yield self.time_at(index)

    def iter_voltages(self) -> Iterator[float]:
        for raw in self.samples:
            yield (
                (raw - self.preamble.y_offset) * self.preamble.y_multiplier + self.preamble.y_zero
            )

    def time_values(self) -> array:
        return array("d", self.iter_times())

    def voltage_values(self) -> array:
        return array("d", self.iter_voltages())
