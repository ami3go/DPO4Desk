"""A lightweight fake of the dpo4000-utils public API for adapter tests."""

from __future__ import annotations

import types
from datetime import datetime, timezone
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
        self.samples = tuple(float(index % 10) for index in range(points))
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
        FakeScope.instances.append(self)

    def connect(self) -> None:
        self.connect_calls += 1
        self.connected = True
        self.acquiring = False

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
        return None

    def supports_decoded_bus_events(self) -> bool:
        return False


def _build_resource_instr(host: str) -> str:
    return f"TCPIP0::{host.strip()}::INSTR"


def _build_resource_socket(host: str, port: int | str = 4000) -> str:
    return f"TCPIP0::{host.strip()}::{int(port)}::SOCKET"


def make_fake_driver_module() -> types.ModuleType:
    module = types.ModuleType("dpo4000_utils")
    module.DPO4000Scope = FakeScope  # type: ignore[attr-defined]
    module.list_visa_resources = lambda: ("USB0::0x0699::0x0401::FAKE0001::INSTR",)  # type: ignore[attr-defined]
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
