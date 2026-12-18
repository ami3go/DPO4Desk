"""Shared contract assertions for every ScopeBackend implementation."""

from __future__ import annotations

import json
import math
from array import array
from pathlib import Path

import pytest

from dpo4desk.backend import (
    AcquisitionConfiguration,
    BackendCapabilities,
    BackendStateError,
    ChannelConfiguration,
    DisplayConfiguration,
    InstrumentIdentity,
    InvalidConfigurationError,
    MathConfiguration,
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    NotConnectedError,
    ScopeBackend,
    SettingsFileError,
    SettingsRestoreResult,
    TriggerConfiguration,
    WaveformTrace,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def assert_backend_contract(backend: ScopeBackend) -> None:
    assert isinstance(backend, ScopeBackend)
    assert not backend.connected

    with pytest.raises(NotConnectedError):
        backend.query_identity()
    with pytest.raises(NotConnectedError):
        backend.capabilities()
    with pytest.raises(NotConnectedError):
        backend.capture_screen_png()
    with pytest.raises(NotConnectedError):
        backend.read_waveform(1)

    resources = backend.list_resources()
    assert isinstance(resources, tuple)
    assert all(isinstance(resource, str) and resource for resource in resources)
    resource = resources[0] if resources else "TEST::DPO4DESK::INSTR"

    assert backend.build_resource("192.0.2.10") == "TCPIP0::192.0.2.10::INSTR"
    assert backend.build_resource("192.0.2.10", protocol="socket", port=4000) == (
        "TCPIP0::192.0.2.10::4000::SOCKET"
    )
    with pytest.raises(InvalidConfigurationError):
        backend.build_resource("")

    with pytest.raises(InvalidConfigurationError):
        backend.connect(resource, timeout_ms=0)

    identity = backend.connect(resource, timeout_ms=1234)
    assert isinstance(identity, InstrumentIdentity)
    assert identity.raw
    assert backend.connected
    with pytest.raises(BackendStateError):
        backend.connect(resource)

    assert backend.query_identity().raw == identity.raw
    capabilities = backend.capabilities()
    assert isinstance(capabilities, BackendCapabilities)
    assert capabilities.name
    assert capabilities.channels
    assert capabilities.supports_waveform_read
    assert capabilities.supports_enabled_waveforms
    assert capabilities.supports_acquisition_control
    assert capabilities.supports_acquisition_setup
    assert capabilities.supports_display_settings
    assert capabilities.supports_file_export
    assert capabilities.supports_settings_files
    assert capabilities.supports_scope_setup_readback
    assert capabilities.supports_channel_configuration
    assert capabilities.supports_math_configuration
    assert capabilities.supports_measurements
    assert capabilities.supports_trigger
    assert capabilities.supports_horizontal_position
    assert capabilities.supports_horizontal_scale

    assert backend.acquisition_running() is False
    backend.run_acquisition()
    assert backend.acquisition_running() is True
    backend.stop_acquisition()
    assert backend.acquisition_running() is False
    backend.single_acquisition()
    assert backend.acquisition_running() is True
    backend.stop_acquisition()
    backend.continuous_acquisition()
    assert backend.acquisition_running() is True
    backend.stop_acquisition()
    backend.force_trigger()

    acquisition_setup = backend.get_acquisition_setup()
    assert isinstance(acquisition_setup, AcquisitionConfiguration)
    assert acquisition_setup.mode
    assert acquisition_setup.record_length is not None
    backend.configure_acquisition(
        AcquisitionConfiguration(
            mode="AVERAGE",
            average_count=32,
            record_length=10_000,
        )
    )
    updated_setup = backend.get_acquisition_setup()
    assert updated_setup.mode == "AVERAGE"
    assert updated_setup.average_count == 32
    assert updated_setup.record_length == 10_000
    display = backend.get_display_settings()
    assert isinstance(display, DisplayConfiguration)
    assert display.backlight
    assert display.persistence
    backend.apply_display_settings(
        DisplayConfiguration(
            backlight="80",
            waveform="70",
            graticule="60",
            persistence="INFINITE",
            message_text="Boundary test",
            message_state=True,
        )
    )
    updated_display = backend.get_display_settings()
    assert updated_display.backlight == "80"
    assert updated_display.waveform == "70"
    assert updated_display.graticule == "60"
    assert updated_display.persistence == "INFINITE"
    assert updated_display.message_text == "Boundary test"
    assert updated_display.message_state is True
    backend.clear_display_message()
    cleared_display = backend.get_display_settings()
    assert cleared_display.message_state is False

    channel = backend.get_channel_configuration(1)
    assert isinstance(channel, ChannelConfiguration)
    assert channel.channel == 1
    assert channel.display is not None
    assert channel.scale is not None
    backend.configure_channel(
        ChannelConfiguration(
            channel=3,
            display=False,
            scale=0.5,
            coupling="AC",
            invert=True,
        )
    )
    updated_channel = backend.get_channel_configuration(3)
    assert updated_channel.display is False
    assert updated_channel.scale == pytest.approx(0.5)
    assert updated_channel.coupling == "AC"
    assert updated_channel.invert is True
    assert backend.set_channel_label(2, "Probe A") == "Probe A"
    assert backend.get_channel_label(2) == "Probe A"
    with pytest.raises(InvalidConfigurationError):
        backend.get_channel_configuration(5)

    math_config = backend.get_math_configuration()
    assert isinstance(math_config, MathConfiguration)
    assert math_config.define is not None
    backend.configure_math(
        MathConfiguration(display=True, define="CH1-CH2", scale=0.2, position=0.5)
    )
    updated_math = backend.get_math_configuration()
    assert updated_math.display is True
    assert updated_math.define == "CH1-CH2"
    assert updated_math.scale == pytest.approx(0.2)
    assert updated_math.position == pytest.approx(0.5)

    setups = backend.get_all_measurement_setups()
    assert len(setups) == 8
    assert all(isinstance(setup, MeasurementSetup) for setup in setups)
    backend.configure_measurement(
        MeasurementConfiguration(
            slot=2,
            measurement_type="MAXIMUM",
            source1="CH1",
        )
    )
    setup = backend.get_measurement_setup(2)
    assert setup.enabled is True
    assert setup.measurement_type == "MAXIMUM"
    assert setup.source1 == "CH1"
    reading = backend.read_measurement(2)
    assert isinstance(reading, MeasurementReading)
    assert reading.slot == 2
    assert reading.raw_value
    assert reading.value is not None
    backend.disable_measurement(2)
    assert backend.get_measurement_setup(2).enabled is False
    backend.configure_measurement(
        MeasurementConfiguration(slot=4, measurement_type="FREQUENCY", source1="CH2")
    )
    backend.disable_all_measurements()
    assert all(not setup.enabled for setup in backend.get_all_measurement_setups())
    with pytest.raises(InvalidConfigurationError):
        backend.get_measurement_setup(9)

    trigger_state = backend.get_trigger_state()
    assert isinstance(trigger_state, str)
    assert trigger_state
    trigger = backend.get_trigger_configuration()
    assert isinstance(trigger, TriggerConfiguration)
    assert trigger.trigger_type == "EDGE"
    assert trigger.mode
    assert trigger.source
    assert trigger.slope
    assert trigger.coupling
    assert trigger.level is not None
    backend.configure_edge_trigger(
        source="CH2",
        slope="FALL",
        coupling="AC",
        mode="NORMAL",
        level=0.5,
    )
    updated_trigger = backend.get_trigger_configuration()
    assert updated_trigger.source == "CH2"
    assert updated_trigger.slope == "FALL"
    assert updated_trigger.coupling == "AC"
    assert updated_trigger.mode == "NORMAL"
    assert updated_trigger.level == pytest.approx(0.5)
    backend.set_horizontal_position(1.25)
    assert backend.get_horizontal_position() == pytest.approx(1.25)
    assert backend.nudge_horizontal_position(0.5) == pytest.approx(1.75)

    png = backend.capture_screen_png()
    assert png.startswith(PNG_SIGNATURE)

    trace = backend.read_waveform("1", points=32)
    assert isinstance(trace, WaveformTrace)
    assert trace.source == "CH1"
    assert trace.sample_count == 32
    assert trace.preamble.record_point_count == 32
    assert trace.start_index == 1
    assert trace.stop_index == 32
    assert isinstance(trace.samples, array)
    assert trace.samples.typecode in {"b", "B", "h", "H", "d"}
    assert math.isfinite(trace.voltage_at(0))
    assert trace.time_at(0) == pytest.approx(trace.preamble.x_zero)
    assert len(trace.time_values()) == trace.sample_count
    assert len(trace.voltage_values()) == trace.sample_count
    enabled = backend.read_enabled_waveforms(points=8)
    assert isinstance(enabled, tuple)
    assert enabled
    assert all(isinstance(item, WaveformTrace) for item in enabled)
    assert all(item.sample_count == 8 for item in enabled)
    scale = backend.get_horizontal_scale()
    assert scale > 0
    setup = backend.read_scope_setup_string()
    assert isinstance(setup, str)
    assert setup

    with pytest.raises(InvalidConfigurationError):
        backend.read_waveform(5)
    with pytest.raises(InvalidConfigurationError):
        backend.read_waveform(1, points=0)

    backend.disconnect()
    assert not backend.connected
    backend.disconnect()  # Idempotent.
    with pytest.raises(NotConnectedError):
        backend.capture_screen_png()


def assert_file_operations_contract(backend: ScopeBackend, tmp_path: Path) -> None:
    resources = backend.list_resources()
    resource = resources[0] if resources else "TEST::DPO4DESK::INSTR"
    if not backend.connected:
        backend.connect(resource)

    png_path = tmp_path / "capture.png"
    saved = backend.save_screen_png(png_path)
    assert Path(saved) == png_path
    assert png_path.read_bytes().startswith(PNG_SIGNATURE)

    csv_path = tmp_path / "waveforms.csv"
    saved = backend.save_waveforms_csv(csv_path)
    assert Path(saved) == csv_path
    assert csv_path.read_text(encoding="utf-8").strip()

    settings_path = tmp_path / "setup.json"
    saved = backend.save_scope_settings(settings_path)
    assert Path(saved) == settings_path
    payload = json.loads(settings_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload.get("setup")

    with pytest.raises(SettingsFileError):
        backend.save_scope_settings(settings_path)
    assert backend.save_scope_settings(settings_path, overwrite=True) == settings_path
    with pytest.raises(SettingsFileError):
        backend.apply_scope_settings(tmp_path / "missing.json")

    result = backend.apply_scope_settings(settings_path, wait_complete=False)
    assert isinstance(result, SettingsRestoreResult)
    assert result.instrument
    assert result.schema_version == 1
    backend.disconnect()
