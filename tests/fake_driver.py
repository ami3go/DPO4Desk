"""A lightweight fake of the dpo4000-utils public API for adapter tests."""

from __future__ import annotations

import json
import types
from array import array
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, ClassVar

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class DPONotConnectedError(Exception):
    pass


class DPOConnectionError(Exception):
    pass


class DPOTimeoutError(DPOConnectionError):
    pass


class DPOProtocolError(Exception):
    pass


class DPOWaveformError(Exception):
    pass


class DPOImageCaptureError(Exception):
    pass


class DPOSettingsError(Exception):
    pass


class DPOCleanupError(Exception):
    pass


@dataclass(frozen=True)
class ChannelConfig:
    channel: int
    display: bool | None = None
    scale: float | None = None
    position: float | None = None
    offset: float | None = None
    coupling: str | None = None
    bandwidth: str | None = None
    invert: bool | None = None
    probe_gain: float | None = None


@dataclass(frozen=True)
class MathConfig:
    display: bool | None = None
    define: str | None = None
    scale: float | None = None
    position: float | None = None


@dataclass(frozen=True)
class MeasurementConfig:
    slot: int
    measurement_type: str
    source1: str = "CH1"
    source2: str | None = None


@dataclass(frozen=True)
class AcquisitionConfig:
    mode: str | None = None
    average_count: str | int | None = None
    record_length: str | float | int | None = None


@dataclass(frozen=True)
class DisplayConfig:
    backlight: str | float | int | None = None
    waveform: str | float | int | None = None
    graticule: str | float | int | None = None
    persistence: str | float | int | None = None
    message_text: str | None = None
    message_state: bool | None = None


@dataclass
class FakeMeasurementSetup:
    slot: int
    state: str
    measurement_type: str
    source1: str
    source2: str
    value: str


class FakePreamble:
    byte_width = 2
    encoding = "RIBINARY"
    binary_format = "RI"
    byte_order = "LSBFirst"
    record_point_count = 1000
    point_format = "Y"
    x_unit = "s"
    x_increment = 1.0e-6
    x_zero = 0.0
    point_offset = 0.0
    y_unit = "V"
    y_multiplier = 0.01
    y_offset = 0.0
    y_zero = 0.0


class FakeWaveform:
    def __init__(self, channel: int, points: int) -> None:
        self.source = f"CH{channel}"
        self.label = f"Fake CH{channel}"
        self.start_index = 1
        self.stop_index = points
        self.requested_encoding = "RIBINARY"
        preamble = FakePreamble()
        preamble.record_point_count = points
        self.preamble = preamble
        self.samples = array("h", (index % 10 for index in range(points)))
        self.acquired_at = datetime(2026, 1, 1, tzinfo=timezone.utc)


class FakeScope:
    instances: ClassVar[list[FakeScope]] = []

    def __init__(
        self,
        resource_name: str | None = None,
        auto_connect: bool = False,
        *,
        timeout_ms: int | None = None,
        read_termination: str | None = None,
        write_termination: str | None = None,
        settings_folder: str = "scope_settings",
    ) -> None:
        self.resource_name = resource_name
        self.auto_connect = auto_connect
        self.timeout_ms = timeout_ms
        self.read_termination = read_termination
        self.write_termination = write_termination
        self.settings_folder = settings_folder
        self.connect_calls = 0
        self.disconnect_calls = 0
        self.connected = False
        self.acquiring = False
        self.channel_configs = {
            channel: {
                "display": "1",
                "scale": "1.0",
                "position": "0",
                "offset": "0",
                "coupling": "DC",
                "bandwidth": "FULL",
                "invert": "0",
                "probe_gain": "1.0",
            }
            for channel in range(1, 5)
        }
        self.channel_labels = {channel: "" for channel in range(1, 5)}
        self.math_config = {
            "display": "0",
            "define": "CH1+CH2",
            "scale": "1.0",
            "position": "0",
        }
        self.measurement_setups = {
            slot: FakeMeasurementSetup(slot, "OFF", "", "", "", "") for slot in range(1, 9)
        }
        self.trigger_state = "AUTO"
        self.trigger_mode = "AUTO"
        self.trigger_source = "CH1"
        self.trigger_slope = "RISE"
        self.trigger_coupling = "DC"
        self.trigger_level = 1.0
        self.horizontal_position = 0.0
        self.acquisition_setup = {
            "mode": "SAMPLE",
            "average_count": "16",
            "record_length": "1000",
        }
        self.display_settings = {
            "backlight": "100",
            "waveform": "100",
            "graticule": "50",
            "persistence": "AUTO",
            "message_text": "",
            "message_state": "0",
        }
        FakeScope.instances.append(self)

    def connect(self) -> None:
        self.connect_calls += 1
        self.connected = True
        self.acquiring = False
        self.channel_configs = {
            channel: {
                "display": "1",
                "scale": "1.0",
                "position": "0",
                "offset": "0",
                "coupling": "DC",
                "bandwidth": "FULL",
                "invert": "0",
                "probe_gain": "1.0",
            }
            for channel in range(1, 5)
        }
        self.channel_labels = {channel: "" for channel in range(1, 5)}
        self.math_config = {
            "display": "0",
            "define": "CH1+CH2",
            "scale": "1.0",
            "position": "0",
        }
        self.measurement_setups = {
            slot: FakeMeasurementSetup(slot, "OFF", "", "", "", "") for slot in range(1, 9)
        }
        self.trigger_state = "AUTO"
        self.trigger_mode = "AUTO"
        self.trigger_source = "CH1"
        self.trigger_slope = "RISE"
        self.trigger_coupling = "DC"
        self.trigger_level = 1.0
        self.horizontal_position = 0.0
        self.acquisition_setup = {
            "mode": "SAMPLE",
            "average_count": "16",
            "record_length": "1000",
        }
        self.display_settings = {
            "backlight": "100",
            "waveform": "100",
            "graticule": "50",
            "persistence": "AUTO",
            "message_text": "",
            "message_state": "0",
        }

    def disconnect(self) -> None:
        self.disconnect_calls += 1
        self.connected = False
        self.acquiring = False

    def query_identity(self) -> str:
        return "TEKTRONIX,DPO4054,FAKE0001,1.0"

    def read_screen_png(self) -> bytes:
        return PNG_SIGNATURE + b"fake-image"

    def read_channel_waveform_data(self, channel: int | str, **kwargs: Any) -> FakeWaveform:
        points = int(kwargs.get("point_count", 16))
        return FakeWaveform(int(channel), points)

    def read_enabled_waveforms(self, **kwargs: Any) -> dict[str, FakeWaveform]:
        points = int(kwargs.get("point_count", 16))
        return {
            f"CH{channel}": FakeWaveform(channel, points)
            for channel in range(1, 5)
            if self.channel_configs[channel]["display"] == "1"
        }

    def get_acquisition_state(self) -> bool:
        return self.acquiring

    def run_acquisition(self) -> None:
        self.acquiring = True

    def stop_acquisition(self) -> None:
        self.acquiring = False

    def single_acquisition(self) -> None:
        self.acquiring = True

    def continuous_acquisition(self) -> None:
        self.acquiring = True

    def force_trigger_event(self) -> None:
        self.trigger_state = "TRIGGER"

    def get_acquisition_setup(self) -> dict[str, str]:
        return dict(self.acquisition_setup)

    def configure_acquisition(self, config: AcquisitionConfig) -> None:
        if config.mode is not None:
            self.acquisition_setup["mode"] = str(config.mode).upper()
        if config.average_count is not None:
            self.acquisition_setup["average_count"] = str(config.average_count)
        if config.record_length is not None:
            self.acquisition_setup["record_length"] = str(config.record_length)

    def get_display_settings(self) -> dict[str, str]:
        return dict(self.display_settings)

    def apply_display_settings(self, config: DisplayConfig) -> None:
        for name in ("backlight", "waveform", "graticule", "persistence"):
            value = getattr(config, name)
            if value is not None:
                self.display_settings[name] = str(value)
        if config.message_text is not None:
            self.display_settings["message_text"] = str(config.message_text)
        if config.message_state is not None:
            self.display_settings["message_state"] = "1" if config.message_state else "0"

    def clear_display_message(self) -> None:
        self.display_settings["message_text"] = ""
        self.display_settings["message_state"] = "0"

    def save_image_path(self, path: str | Path = "") -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(PNG_SIGNATURE + b"fake-image")
        return target

    def save_all_channels_to_single_csv(self, filename: str | Path) -> Path:
        target = Path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("time_s,CH1_V\n0.0,0.0\n", encoding="utf-8")
        return target

    def save_scope_settings(
        self,
        file_name: str | Path | None = None,
        ask_before_overwrite: bool = True,
    ) -> Path:
        if file_name is None:
            raise ValueError("file_name is required in the fake driver")
        target = Path(file_name)
        if target.exists() and ask_before_overwrite:
            raise FileExistsError(f"Scope setup file already exists: {target}")
        payload = {
            "schema_version": 1,
            "instrument": "TEKTRONIX,DPO4054,FAKE0001,1.0",
            "saved_at": "2026-01-01T00:00:00",
            "setup_format": "tektronix_scpi_lrn",
            "setup": "FAKE SETUP",
        }
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=4), encoding="utf-8")
        return target

    def apply_scope_settings(
        self,
        file_name: str | Path,
        wait_complete: bool = False,
        check_error: bool = True,
        restore_delay_s: float = 2.0,
        opc_timeout_ms: int = 30000,
        *,
        allow_legacy: bool = True,
        allow_incompatible: bool = False,
    ) -> dict[str, Any]:
        del wait_complete, check_error, restore_delay_s, opc_timeout_ms
        del allow_legacy, allow_incompatible
        return json.loads(Path(file_name).read_text(encoding="utf-8"))

    def get_trigger_state(self) -> str:
        return self.trigger_state

    def get_trigger_configuration(self) -> dict[str, Any]:
        return {
            "trigger_type": "EDGE",
            "mode": self.trigger_mode,
            "source": self.trigger_source,
            "slope": self.trigger_slope,
            "coupling": self.trigger_coupling,
            "level": f"{self.trigger_level:g}",
        }

    def configure_edge_trigger(
        self,
        *,
        source: str,
        slope: str,
        coupling: str,
        mode: str,
        level: str | float,
    ) -> None:
        self.trigger_source = str(source).upper()
        self.trigger_slope = str(slope).upper()
        self.trigger_coupling = str(coupling).upper()
        self.trigger_mode = str(mode).upper()
        self.trigger_level = float(level)

    def get_horizontal_position(self) -> float:
        return self.horizontal_position

    def set_horizontal_position(self, position: str | float) -> None:
        self.horizontal_position = float(position)

    def nudge_horizontal_position(self, delta: str | float) -> float:
        self.horizontal_position += float(delta)
        return self.horizontal_position

    def get_horizontal_scale(self) -> float:
        return 1.0e-3

    def get_channel_configuration(self, channel: int | str) -> dict[str, str]:
        return dict(self.channel_configs[int(channel)])

    def configure_channel(self, config: ChannelConfig) -> None:
        current = self.channel_configs[int(config.channel)]
        for name in (
            "display",
            "scale",
            "position",
            "offset",
            "coupling",
            "bandwidth",
            "invert",
            "probe_gain",
        ):
            value = getattr(config, name)
            if value is None:
                continue
            if name in {"display", "invert"}:
                current[name] = "1" if value else "0"
            else:
                current[name] = str(value)

    def get_channel_label(self, channel: int | str) -> str:
        return self.channel_labels[int(channel)]

    def set_channel_label(self, channel: int | str, label: str) -> None:
        self.channel_labels[int(channel)] = str(label)[:30]

    def get_math_configuration(self) -> dict[str, str]:
        return dict(self.math_config)

    def configure_math(self, config: MathConfig) -> None:
        for name in ("display", "define", "scale", "position"):
            value = getattr(config, name)
            if value is None:
                continue
            if name == "display":
                self.math_config[name] = "1" if value else "0"
            else:
                self.math_config[name] = str(value)

    def get_measurement_setup(self, slot: int | str) -> FakeMeasurementSetup:
        return self.measurement_setups[int(slot)]

    def get_all_measurement_setups(self) -> dict[int, FakeMeasurementSetup]:
        return dict(self.measurement_setups)

    def add_measurement(self, config: MeasurementConfig) -> None:
        slot = int(config.slot)
        self.measurement_setups[slot] = FakeMeasurementSetup(
            slot=slot,
            state="ON",
            measurement_type=config.measurement_type,
            source1=config.source1,
            source2=config.source2 or "",
            value=f"{1.0 + 0.1 * slot:.3f}",
        )

    def disable_measurement(self, slot: int | str) -> None:
        slot_number = int(slot)
        current = self.measurement_setups[slot_number]
        self.measurement_setups[slot_number] = FakeMeasurementSetup(
            slot=slot_number,
            state="OFF",
            measurement_type=current.measurement_type,
            source1=current.source1,
            source2=current.source2,
            value="",
        )

    def disable_all_measurements(self) -> None:
        for slot in range(1, 9):
            self.disable_measurement(slot)

    def read_measurement_value(self, slot: int | str) -> str:
        return self.measurement_setups[int(slot)].value

    def supports_decoded_bus_events(self) -> bool:
        return False


def _build_resource_instr(host: str) -> str:
    return f"TCPIP0::{host.strip()}::INSTR"


def _build_resource_socket(host: str, port: int | str = 4000) -> str:
    return f"TCPIP0::{host.strip()}::{int(port)}::SOCKET"


def make_fake_driver_module() -> types.ModuleType:
    module = types.ModuleType("dpo4000_utils")
    module.DPO4000Scope = FakeScope  # type: ignore[attr-defined]
    module.ChannelConfig = ChannelConfig  # type: ignore[attr-defined]
    module.MathConfig = MathConfig  # type: ignore[attr-defined]
    module.MeasurementConfig = MeasurementConfig  # type: ignore[attr-defined]
    module.AcquisitionConfig = AcquisitionConfig  # type: ignore[attr-defined]
    module.DisplayConfig = DisplayConfig  # type: ignore[attr-defined]
    module.list_visa_resources = lambda: ("USB0::0x0699::0x0401::FAKE0001::INSTR",)  # type: ignore[attr-defined]
    module.read_scope_setup_string = lambda _scope: "FAKE SETUP"  # type: ignore[attr-defined]
    module.build_tcpip_instr_resource = _build_resource_instr  # type: ignore[attr-defined]
    module.build_tcpip_socket_resource = _build_resource_socket  # type: ignore[attr-defined]
    for name, value in {
        "DPONotConnectedError": DPONotConnectedError,
        "DPOConnectionError": DPOConnectionError,
        "DPOTimeoutError": DPOTimeoutError,
        "DPOProtocolError": DPOProtocolError,
        "DPOWaveformError": DPOWaveformError,
        "DPOImageCaptureError": DPOImageCaptureError,
        "DPOSettingsError": DPOSettingsError,
        "DPOCleanupError": DPOCleanupError,
    }.items():
        setattr(module, name, value)
    return module
