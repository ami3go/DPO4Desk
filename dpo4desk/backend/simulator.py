"""Deterministic offline backend for DPO4Desk.

The simulator is intentionally independent of PyVISA, network access and the
real driver. It implements the same contract as ``TektronixDriverBackend`` and
is used by GUI development, Qt smoke tests and contract tests.
"""

from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from .errors import (
    AcquisitionFailedError,
    BackendError,
    BackendStateError,
    ConnectionFailedError,
    DataDecodeError,
    InvalidConfigurationError,
    NotConnectedError,
    ScreenshotError,
)
from .models import (
    BackendCapabilities,
    ChannelConfiguration,
    EthernetProtocol,
    InstrumentIdentity,
    MathConfiguration,
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    WaveformPreamble,
    WaveformTrace,
)
from .validation import (
    normalize_channel,
    normalize_measurement_slot,
    validate_point_count,
    validate_timeout_ms,
)

SIMULATED_RESOURCE = "USB0::0x0699::0x0401::SIM0001::INSTR"
SIMULATED_IDENTITY = InstrumentIdentity(
    raw="TEKTRONIX,DPO4054,SIM0001,1.0.0",
    manufacturer="TEKTRONIX",
    model="DPO4054",
    serial="SIM0001",
    firmware="1.0.0",
)
_SIMULATED_ACQUIRED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
_DEFAULT_POINTS = 1000


def _default_channel_configurations() -> dict[int, ChannelConfiguration]:
    return {
        channel: ChannelConfiguration(
            channel=channel,
            display=True,
            scale=1.0,
            position=0.0,
            offset=0.0,
            coupling="DC",
            bandwidth="FULL",
            invert=False,
            probe_gain=1.0,
        )
        for channel in range(1, 5)
    }


def _default_math_configuration() -> MathConfiguration:
    return MathConfiguration(
        display=False,
        define="CH1+CH2",
        scale=1.0,
        position=0.0,
    )


def _default_measurement_setups() -> dict[int, MeasurementSetup]:
    return {
        slot: MeasurementSetup(
            slot=slot,
            enabled=False,
            measurement_type="",
            source1="",
            source2=None,
            value=None,
        )
        for slot in range(1, 9)
    }


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    checksum = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", checksum)


def _build_png(width: int = 160, height: int = 120) -> bytes:
    """Build a deterministic RGB PNG without optional image dependencies."""

    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)  # PNG filter type: None
        for x in range(width):
            scanlines.extend((x % 256, y % 256, (x + y) % 256))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(bytes(scanlines), level=9))
        + _png_chunk(b"IEND", b"")
    )


_SIMULATED_PNG = _build_png()


@dataclass(slots=True)
class SimulatorFaults:
    """Reproducible failure switches for simulator tests."""

    fail_connect: bool = False
    fail_disconnect: bool = False
    fail_screenshot: bool = False
    fail_waveform: bool = False
    fail_acquisition_control: bool = False
    fail_channel_configuration: bool = False
    fail_math_configuration: bool = False
    fail_measurements: bool = False
    empty_waveform: bool = False
    malformed_waveform: bool = False


class SimulatorBackend:
    """Offline implementation of :class:`dpo4desk.backend.ScopeBackend`."""

    def __init__(
        self,
        *,
        faults: SimulatorFaults | None = None,
        resources: tuple[str, ...] = (SIMULATED_RESOURCE,),
    ) -> None:
        self._faults = faults or SimulatorFaults()
        self._resources = tuple(str(resource) for resource in resources)
        self._connected = False
        self._resource = ""
        self._timeout_ms = 20_000
        self._acquiring = False
        self._channel_configs = _default_channel_configurations()
        self._channel_labels = {channel: "" for channel in range(1, 5)}
        self._math_config = _default_math_configuration()
        self._measurement_setups = _default_measurement_setups()

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def resource_name(self) -> str:
        return self._resource

    def list_resources(self) -> tuple[str, ...]:
        return self._resources

    def build_resource(
        self,
        host: str,
        *,
        protocol: EthernetProtocol = EthernetProtocol.VXI11,
        port: int = 4000,
    ) -> str:
        value = str(host).strip()
        if not value:
            raise InvalidConfigurationError("Ethernet host must not be empty.")
        try:
            protocol_value = EthernetProtocol(protocol)
        except ValueError as exc:
            raise InvalidConfigurationError(
                f"Unsupported Ethernet protocol: {protocol!r}."
            ) from exc
        if protocol_value is EthernetProtocol.VXI11:
            return f"TCPIP0::{value}::INSTR"
        if isinstance(port, bool):
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.")
        try:
            port_number = int(port)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.") from exc
        if port_number < 1 or port_number > 65535:
            raise InvalidConfigurationError("Socket port must be between 1 and 65535.")
        return f"TCPIP0::{value}::{port_number}::SOCKET"

    def connect(
        self,
        resource_name: str,
        *,
        timeout_ms: int = 20_000,
    ) -> InstrumentIdentity:
        if self._connected:
            raise BackendStateError("Backend is already connected.")
        resource = str(resource_name).strip()
        if not resource:
            raise InvalidConfigurationError("VISA resource cannot be empty.")
        timeout = validate_timeout_ms(timeout_ms)
        if self._faults.fail_connect:
            raise ConnectionFailedError(f"Simulated connection failure for {resource}.")
        self._resource = resource
        self._timeout_ms = timeout
        self._connected = True
        self._acquiring = False
        self._channel_configs = _default_channel_configurations()
        self._channel_labels = {channel: "" for channel in range(1, 5)}
        self._math_config = _default_math_configuration()
        self._measurement_setups = _default_measurement_setups()
        return SIMULATED_IDENTITY

    def disconnect(self) -> None:
        was_connected = self._connected
        self._connected = False
        self._resource = ""
        self._acquiring = False
        if was_connected and self._faults.fail_disconnect:
            raise ConnectionFailedError("Simulated disconnect failure.")

    def query_identity(self) -> InstrumentIdentity:
        self._require_connected()
        return SIMULATED_IDENTITY

    def capabilities(self) -> BackendCapabilities:
        self._require_connected()
        return BackendCapabilities(
            name="simulator",
            model=SIMULATED_IDENTITY.model,
            is_simulated=True,
            channels=(1, 2, 3, 4),
            supports_screen_capture=True,
            supports_waveform_read=True,
            supports_acquisition_control=True,
            supports_channel_configuration=True,
            supports_math_configuration=True,
            supports_measurements=True,
            supports_decoded_bus_events=False,
        )

    def capture_screen_png(self) -> bytes:
        self._require_connected()
        if self._faults.fail_screenshot:
            raise ScreenshotError("Simulated screen capture failure.")
        return _SIMULATED_PNG

    def acquisition_running(self) -> bool:
        self._require_connected()
        return self._acquiring

    def run_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = True

    def stop_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = False

    def single_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = True

    def continuous_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = True

    def force_trigger(self) -> None:
        self._require_connected()
        self._require_acquisition_control()

    def get_channel_configuration(self, channel: int | str) -> ChannelConfiguration:
        self._require_connected()
        self._require_channel_configuration()
        channel_number = normalize_channel(channel)
        return self._channel_configs[channel_number]

    def configure_channel(self, configuration: ChannelConfiguration) -> None:
        self._require_connected()
        self._require_channel_configuration()
        channel_number = normalize_channel(configuration.channel)
        current = self._channel_configs[channel_number]
        updates = {
            name: value
            for name in (
                "display",
                "scale",
                "position",
                "offset",
                "coupling",
                "bandwidth",
                "invert",
                "probe_gain",
            )
            if (value := getattr(configuration, name)) is not None
        }
        self._channel_configs[channel_number] = replace(current, **updates)

    def get_channel_label(self, channel: int | str) -> str:
        self._require_connected()
        self._require_channel_configuration()
        channel_number = normalize_channel(channel)
        return self._channel_labels[channel_number]

    def set_channel_label(self, channel: int | str, label: str) -> str:
        self._require_connected()
        self._require_channel_configuration()
        channel_number = normalize_channel(channel)
        clean_label = str(label)[:30]
        self._channel_labels[channel_number] = clean_label
        return clean_label

    def get_math_configuration(self) -> MathConfiguration:
        self._require_connected()
        self._require_math_configuration()
        return self._math_config

    def configure_math(self, configuration: MathConfiguration) -> None:
        self._require_connected()
        self._require_math_configuration()
        updates = {
            name: value
            for name in ("display", "define", "scale", "position")
            if (value := getattr(configuration, name)) is not None
        }
        self._math_config = replace(self._math_config, **updates)

    def get_measurement_setup(self, slot: int | str) -> MeasurementSetup:
        self._require_connected()
        self._require_measurements()
        slot_number = normalize_measurement_slot(slot)
        return self._measurement_setups[slot_number]

    def get_all_measurement_setups(self) -> tuple[MeasurementSetup, ...]:
        self._require_connected()
        self._require_measurements()
        return tuple(self._measurement_setups[slot] for slot in range(1, 9))

    def configure_measurement(self, configuration: MeasurementConfiguration) -> None:
        self._require_connected()
        self._require_measurements()
        slot = normalize_measurement_slot(configuration.slot)
        measurement_type = configuration.measurement_type.strip()
        source1 = configuration.source1.strip()
        if not measurement_type:
            raise InvalidConfigurationError("Measurement type must not be empty.")
        if not source1:
            raise InvalidConfigurationError("Measurement source must not be empty.")
        self._measurement_setups[slot] = MeasurementSetup(
            slot=slot,
            enabled=True,
            measurement_type=measurement_type,
            source1=source1,
            source2=(configuration.source2 or "").strip() or None,
            value=f"{1.0 + 0.1 * slot:.3f}",
        )

    def disable_measurement(self, slot: int | str) -> None:
        self._require_connected()
        self._require_measurements()
        slot_number = normalize_measurement_slot(slot)
        current = self._measurement_setups[slot_number]
        self._measurement_setups[slot_number] = replace(current, enabled=False, value=None)

    def disable_all_measurements(self) -> None:
        self._require_connected()
        self._require_measurements()
        for slot in range(1, 9):
            current = self._measurement_setups[slot]
            self._measurement_setups[slot] = replace(current, enabled=False, value=None)

    def read_measurement(self, slot: int | str) -> MeasurementReading:
        self._require_connected()
        self._require_measurements()
        slot_number = normalize_measurement_slot(slot)
        setup = self._measurement_setups[slot_number]
        if not setup.enabled:
            raise InvalidConfigurationError(f"Measurement slot {slot_number} is not enabled.")
        raw_value = setup.value or ""
        try:
            numeric_value = float(raw_value)
        except ValueError:
            numeric_value = None
        return MeasurementReading(
            slot=slot_number,
            raw_value=raw_value,
            value=numeric_value,
            unit=None,
            acquired_at=_SIMULATED_ACQUIRED_AT,
        )

    def read_waveform(
        self,
        channel: int | str,
        *,
        points: int | None = None,
    ) -> WaveformTrace:
        self._require_connected()
        channel_number = normalize_channel(channel)
        if self._faults.fail_waveform:
            raise AcquisitionFailedError("Simulated waveform acquisition failure.")
        if self._faults.malformed_waveform:
            raise DataDecodeError("Simulated malformed waveform data.")
        count = validate_point_count(points)
        if count is None:
            count = _DEFAULT_POINTS
        if self._faults.empty_waveform:
            samples: tuple[float, ...] = ()
        else:
            amplitude = 50.0 + 5.0 * channel_number
            samples = tuple(
                round(
                    amplitude * math.sin(2.0 * math.pi * index / max(count, 1)) + 100.0,
                    6,
                )
                for index in range(count)
            )
        preamble = WaveformPreamble(
            byte_width=2,
            encoding="RIBINARY",
            binary_format="RI",
            byte_order="LSBFirst",
            record_point_count=len(samples),
            point_format="Y",
            x_unit="s",
            x_increment=1.0e-6,
            x_zero=0.0,
            point_offset=0.0,
            y_unit="V",
            y_multiplier=0.01,
            y_offset=0.0,
            y_zero=0.0,
        )
        return WaveformTrace(
            source=f"CH{channel_number}",
            label=f"Simulated CH{channel_number}",
            start_index=1,
            stop_index=max(len(samples), 0),
            requested_encoding="RIBINARY",
            preamble=preamble,
            samples=samples,
            acquired_at=_SIMULATED_ACQUIRED_AT,
        )

    def _require_connected(self) -> None:
        if not self._connected:
            raise NotConnectedError("Oscilloscope is not connected.")

    def _require_acquisition_control(self) -> None:
        if self._faults.fail_acquisition_control:
            raise AcquisitionFailedError("Simulated acquisition control failure.")

    def _require_channel_configuration(self) -> None:
        if self._faults.fail_channel_configuration:
            raise BackendError("Simulated channel configuration failure.")

    def _require_math_configuration(self) -> None:
        if self._faults.fail_math_configuration:
            raise BackendError("Simulated MATH configuration failure.")

    def _require_measurements(self) -> None:
        if self._faults.fail_measurements:
            raise BackendError("Simulated measurement failure.")

    @property
    def timeout_ms(self) -> int:
        return self._timeout_ms


__all__ = [
    "SIMULATED_IDENTITY",
    "SIMULATED_RESOURCE",
    "SimulatorBackend",
    "SimulatorFaults",
]
