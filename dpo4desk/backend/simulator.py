"""Deterministic offline backend for DPO4Desk.

The simulator is intentionally independent of PyVISA, network access and the
real driver. It implements the same contract as ``TektronixDriverBackend`` and
is used by GUI development, Qt smoke tests and contract tests.
"""

from __future__ import annotations

import json
import math
import struct
import zlib
from array import array
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from .errors import (
    AcquisitionFailedError,
    BackendError,
    BackendStateError,
    ConnectionFailedError,
    DataDecodeError,
    FileOperationError,
    InvalidConfigurationError,
    NotConnectedError,
    ScreenshotError,
    SettingsFileError,
)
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


def _default_display_configuration() -> DisplayConfiguration:
    return DisplayConfiguration(
        backlight="100",
        waveform="100",
        graticule="50",
        persistence="AUTO",
        message_text="",
        message_state=False,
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


def _output_path(value: str | Path) -> Path:
    text = str(value).strip()
    if not text:
        raise InvalidConfigurationError("Output path must not be empty.")
    return Path(text).expanduser()


def _input_path(value: str | Path) -> Path:
    text = str(value).strip()
    if not text:
        raise InvalidConfigurationError("Settings path must not be empty.")
    return Path(text).expanduser()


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
    fail_trigger: bool = False
    fail_acquisition_setup: bool = False
    fail_display_settings: bool = False
    fail_file_export: bool = False
    fail_settings_files: bool = False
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
        self._trigger_state = "AUTO"
        self._trigger_mode = "AUTO"
        self._trigger_source = "CH1"
        self._trigger_slope = "RISE"
        self._trigger_coupling = "DC"
        self._trigger_level = 1.0
        self._horizontal_position = 0.0
        self._horizontal_scale = 1.0e-3
        self._acquisition_setup = AcquisitionConfiguration(
            mode="SAMPLE",
            average_count=16,
            record_length=1000,
        )
        self._display_configuration = _default_display_configuration()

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
        self._trigger_state = "AUTO"
        self._trigger_mode = "AUTO"
        self._trigger_source = "CH1"
        self._trigger_slope = "RISE"
        self._trigger_coupling = "DC"
        self._trigger_level = 1.0
        self._horizontal_position = 0.0
        self._horizontal_scale = 1.0e-3
        self._acquisition_setup = AcquisitionConfiguration(
            mode="SAMPLE",
            average_count=16,
            record_length=1000,
        )
        self._display_configuration = _default_display_configuration()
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
            supports_enabled_waveforms=True,
            supports_acquisition_control=True,
            supports_acquisition_setup=True,
            supports_display_settings=True,
            supports_file_export=True,
            supports_settings_files=True,
            supports_scope_setup_readback=True,
            supports_channel_configuration=True,
            supports_math_configuration=True,
            supports_measurements=True,
            supports_trigger=True,
            supports_horizontal_position=True,
            supports_horizontal_scale=True,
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
        self._trigger_state = "ARMED"

    def stop_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = False
        self._trigger_state = "READY"

    def single_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = True
        self._trigger_state = "ARMED"

    def continuous_acquisition(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._acquiring = True
        self._trigger_state = "ARMED"

    def force_trigger(self) -> None:
        self._require_connected()
        self._require_acquisition_control()
        self._trigger_state = "TRIGGER"

    def get_acquisition_setup(self) -> AcquisitionConfiguration:
        self._require_connected()
        self._require_acquisition_setup()
        return self._acquisition_setup

    def configure_acquisition(self, configuration: AcquisitionConfiguration) -> None:
        self._require_connected()
        self._require_acquisition_setup()
        updates: dict[str, object] = {}
        if configuration.mode is not None:
            mode = str(configuration.mode).strip().upper()
            if mode not in {"SAMPLE", "PEAKDETECT", "HIRES", "AVERAGE", "ENVELOPE"}:
                raise InvalidConfigurationError(f"Unsupported acquisition mode: {mode!r}.")
            updates["mode"] = mode
        if configuration.average_count is not None:
            count = int(configuration.average_count)
            if count not in {2, 4, 8, 16, 32, 64, 128, 256, 512}:
                raise InvalidConfigurationError(
                    "Average count must be one of 2, 4, 8, 16, 32, 64, 128, 256, 512."
                )
            updates["average_count"] = count
        if configuration.record_length is not None:
            length = int(configuration.record_length)
            if length <= 0:
                raise InvalidConfigurationError("Record length must be positive.")
            updates["record_length"] = length
        self._acquisition_setup = replace(self._acquisition_setup, **updates)

    def get_display_settings(self) -> DisplayConfiguration:
        self._require_connected()
        self._require_display_settings()
        return self._display_configuration

    def apply_display_settings(self, configuration: DisplayConfiguration) -> None:
        self._require_connected()
        self._require_display_settings()
        updates: dict[str, object] = {}
        for name in ("backlight", "waveform", "graticule", "persistence"):
            value = getattr(configuration, name)
            if value is not None:
                updates[name] = str(value).strip()
        if configuration.message_text is not None:
            updates["message_text"] = str(configuration.message_text).strip()
        if configuration.message_state is not None:
            updates["message_state"] = bool(configuration.message_state)
        self._display_configuration = replace(self._display_configuration, **updates)

    def clear_display_message(self) -> None:
        self._require_connected()
        self._require_display_settings()
        self._display_configuration = replace(
            self._display_configuration,
            message_text="",
            message_state=False,
        )

    def save_screen_png(self, path: str | Path) -> Path:
        self._require_connected()
        self._require_file_export()
        target = _output_path(path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(_SIMULATED_PNG)
        except OSError as exc:
            raise FileOperationError(f"Could not write screenshot {target}: {exc}") from exc
        return target

    def save_waveforms_csv(self, path: str | Path) -> Path:
        self._require_connected()
        self._require_file_export()
        target = _output_path(path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                "time_s,CH1_V\n0.0,0.0\n0.001,0.5\n0.002,1.0\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise FileOperationError(f"Could not write waveform CSV {target}: {exc}") from exc
        return target

    def save_scope_settings(
        self,
        path: str | Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        self._require_connected()
        self._require_settings_files()
        target = _output_path(path)
        if target.exists() and not overwrite:
            raise SettingsFileError(f"Scope setup file already exists: {target}")
        payload = {
            "schema_version": 1,
            "instrument": SIMULATED_IDENTITY.raw,
            "saved_at": "2026-01-01T00:00:00",
            "setup_format": "tektronix_scpi_lrn",
            "setup": "SIMULATED SETUP",
        }
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=4), encoding="utf-8")
        except OSError as exc:
            raise SettingsFileError(f"Could not write scope setup file {target}: {exc}") from exc
        return target

    def apply_scope_settings(
        self,
        path: str | Path,
        *,
        wait_complete: bool = False,
    ) -> SettingsRestoreResult:
        del wait_complete
        self._require_connected()
        self._require_settings_files()
        target = _input_path(path)
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SettingsFileError(f"Could not load scope setup file {target}: {exc}") from exc
        if not isinstance(payload, dict) or "setup" not in payload:
            raise SettingsFileError(f"Scope setup file is not valid: {target}")
        return SettingsRestoreResult(
            instrument=str(payload.get("instrument", "") or "") or None,
            schema_version=(
                int(payload["schema_version"])
                if isinstance(payload.get("schema_version"), int)
                else None
            ),
            source_path=target,
        )

    def read_scope_setup_string(self) -> str:
        self._require_connected()
        self._require_settings_files()
        return "SIMULATED SETUP"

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

    def get_trigger_state(self) -> str:
        self._require_connected()
        self._require_trigger()
        return self._trigger_state

    def get_trigger_configuration(self) -> TriggerConfiguration:
        self._require_connected()
        self._require_trigger()
        return TriggerConfiguration(
            trigger_type="EDGE",
            mode=self._trigger_mode,
            source=self._trigger_source,
            slope=self._trigger_slope,
            coupling=self._trigger_coupling,
            level=self._trigger_level,
            raw_level=f"{self._trigger_level:g}",
        )

    def configure_edge_trigger(
        self,
        *,
        source: str,
        slope: str,
        coupling: str,
        mode: str,
        level: float,
    ) -> None:
        self._require_connected()
        self._require_trigger()
        source_text = str(source).strip().upper()
        slope_text = str(slope).strip().upper()
        coupling_text = str(coupling).strip().upper()
        mode_text = str(mode).strip().upper()
        if source_text not in {"CH1", "CH2", "CH3", "CH4", "AUX", "LINE"}:
            raise InvalidConfigurationError(f"Unsupported trigger source: {source!r}.")
        if slope_text not in {"RISE", "FALL", "EITHER"}:
            raise InvalidConfigurationError(f"Unsupported trigger slope: {slope!r}.")
        if coupling_text not in {"DC", "AC", "HFREJ", "LFREJ", "NOISEREJ"}:
            raise InvalidConfigurationError(f"Unsupported trigger coupling: {coupling!r}.")
        if mode_text not in {"AUTO", "NORMAL"}:
            raise InvalidConfigurationError(f"Unsupported trigger mode: {mode!r}.")
        try:
            level_value = float(level)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Trigger level must be numeric.") from exc
        if not math.isfinite(level_value):
            raise InvalidConfigurationError("Trigger level must be finite.")
        self._trigger_source = source_text
        self._trigger_slope = slope_text
        self._trigger_coupling = coupling_text
        self._trigger_mode = mode_text
        self._trigger_level = level_value
        self._trigger_state = "AUTO"

    def get_horizontal_position(self) -> float:
        self._require_connected()
        self._require_trigger()
        return self._horizontal_position

    def set_horizontal_position(self, position: float) -> None:
        self._require_connected()
        self._require_trigger()
        try:
            value = float(position)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Horizontal position must be numeric.") from exc
        if not math.isfinite(value):
            raise InvalidConfigurationError("Horizontal position must be finite.")
        self._horizontal_position = value

    def nudge_horizontal_position(self, delta: float) -> float:
        self._require_connected()
        self._require_trigger()
        try:
            change = float(delta)
        except (TypeError, ValueError) as exc:
            raise InvalidConfigurationError("Horizontal nudge must be numeric.") from exc
        if not math.isfinite(change):
            raise InvalidConfigurationError("Horizontal nudge must be finite.")
        self._horizontal_position += change
        return self._horizontal_position

    def get_horizontal_scale(self) -> float:
        self._require_connected()
        self._require_trigger()
        return self._horizontal_scale

    def read_waveform(
        self,
        channel: int | str,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> WaveformTrace:
        self._require_connected()
        channel_number = normalize_channel(channel)
        requested_encoding = str(encoding or "RIBINARY").strip().upper() or "RIBINARY"
        width = 2 if sample_width is None else int(sample_width)
        if width not in (1, 2):
            raise InvalidConfigurationError("Waveform sample width must be 1 or 2 bytes.")
        if self._faults.fail_waveform:
            raise AcquisitionFailedError("Simulated waveform acquisition failure.")
        if self._faults.malformed_waveform:
            raise DataDecodeError("Simulated malformed waveform data.")
        count = validate_point_count(points)
        if count is None:
            count = _DEFAULT_POINTS
        if self._faults.empty_waveform:
            samples = array("d")
        else:
            amplitude = 50.0 + 5.0 * channel_number
            samples = array(
                "d",
                (
                    round(
                        amplitude * math.sin(2.0 * math.pi * index / max(count, 1)) + 100.0,
                        6,
                    )
                    for index in range(count)
                ),
            )
        preamble = WaveformPreamble(
            byte_width=width,
            encoding=requested_encoding,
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
            requested_encoding=requested_encoding,
            preamble=preamble,
            samples=samples,
            acquired_at=_SIMULATED_ACQUIRED_AT,
        )

    def read_enabled_waveforms(
        self,
        *,
        points: int | None = None,
        encoding: str | None = None,
        sample_width: int | None = None,
    ) -> tuple[WaveformTrace, ...]:
        self._require_connected()
        return tuple(
            self.read_waveform(
                channel,
                points=points,
                encoding=encoding,
                sample_width=sample_width,
            )
            for channel in range(1, 5)
            if self._channel_configs[channel].display
        )

    def _require_connected(self) -> None:
        if not self._connected:
            raise NotConnectedError("Oscilloscope is not connected.")

    def _require_acquisition_control(self) -> None:
        if self._faults.fail_acquisition_control:
            raise AcquisitionFailedError("Simulated acquisition control failure.")

    def _require_acquisition_setup(self) -> None:
        if self._faults.fail_acquisition_setup:
            raise BackendError("Simulated acquisition setup failure.")

    def _require_display_settings(self) -> None:
        if self._faults.fail_display_settings:
            raise BackendError("Simulated display settings failure.")

    def _require_file_export(self) -> None:
        if self._faults.fail_file_export:
            raise FileOperationError("Simulated file export failure.")

    def _require_settings_files(self) -> None:
        if self._faults.fail_settings_files:
            raise SettingsFileError("Simulated settings file failure.")

    def _require_channel_configuration(self) -> None:
        if self._faults.fail_channel_configuration:
            raise BackendError("Simulated channel configuration failure.")

    def _require_math_configuration(self) -> None:
        if self._faults.fail_math_configuration:
            raise BackendError("Simulated MATH configuration failure.")

    def _require_measurements(self) -> None:
        if self._faults.fail_measurements:
            raise BackendError("Simulated measurement failure.")

    def _require_trigger(self) -> None:
        if self._faults.fail_trigger:
            raise BackendError("Simulated trigger failure.")

    @property
    def timeout_ms(self) -> int:
        return self._timeout_ms


__all__ = [
    "SIMULATED_IDENTITY",
    "SIMULATED_RESOURCE",
    "SimulatorBackend",
    "SimulatorFaults",
]
