from __future__ import annotations

import pytest

from dpo4desk.backend import (
    AcquisitionFailedError,
    BackendError,
    ConnectionFailedError,
    DataDecodeError,
    FileOperationError,
    NotConnectedError,
    ScreenshotError,
    SettingsFileError,
    SimulatorBackend,
    SimulatorFaults,
)
from tests.backend_contract_cases import (
    PNG_SIGNATURE,
    assert_backend_contract,
    assert_file_operations_contract,
)


def test_simulator_satisfies_backend_contract() -> None:
    assert_backend_contract(SimulatorBackend())


def test_simulator_satisfies_file_operations_contract(tmp_path) -> None:
    assert_file_operations_contract(SimulatorBackend(), tmp_path)


def test_simulator_is_deterministic() -> None:
    first = SimulatorBackend()
    second = SimulatorBackend()
    for backend in (first, second):
        backend.connect("SIM::RESOURCE::INSTR", timeout_ms=500)
    first_png = first.capture_screen_png()
    second_png = second.capture_screen_png()
    assert first_png == second_png
    assert first_png.startswith(PNG_SIGNATURE)
    first_trace = first.read_waveform(2, points=64)
    second_trace = second.read_waveform(2, points=64)
    assert first_trace.samples == second_trace.samples
    assert first_trace.preamble == second_trace.preamble
    assert first_trace.acquired_at == second_trace.acquired_at


def test_simulator_empty_waveform_is_explicit() -> None:
    backend = SimulatorBackend(faults=SimulatorFaults(empty_waveform=True))
    backend.connect("SIM::RESOURCE::INSTR")
    trace = backend.read_waveform(1, points=100)
    assert trace.sample_count == 0
    assert trace.preamble.record_point_count == 0


@pytest.mark.parametrize(
    ("fault", "expected", "call"),
    [
        (
            "fail_connect",
            ConnectionFailedError,
            lambda backend: backend.connect("SIM::RESOURCE::INSTR"),
        ),
        (
            "fail_screenshot",
            ScreenshotError,
            lambda backend: (backend.connect("SIM::RESOURCE::INSTR"), backend.capture_screen_png()),
        ),
        (
            "fail_waveform",
            AcquisitionFailedError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.read_waveform(1, points=10),
            ),
        ),
        (
            "malformed_waveform",
            DataDecodeError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.read_waveform(1, points=10),
            ),
        ),
        (
            "fail_acquisition_control",
            AcquisitionFailedError,
            lambda backend: (backend.connect("SIM::RESOURCE::INSTR"), backend.run_acquisition()),
        ),
        (
            "fail_channel_configuration",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_channel_configuration(1),
            ),
        ),
        (
            "fail_math_configuration",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_math_configuration(),
            ),
        ),
        (
            "fail_measurements",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_all_measurement_setups(),
            ),
        ),
        (
            "fail_trigger",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_trigger_configuration(),
            ),
        ),
        (
            "fail_acquisition_setup",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_acquisition_setup(),
            ),
        ),
        (
            "fail_display_settings",
            BackendError,
            lambda backend: (
                backend.connect("SIM::RESOURCE::INSTR"),
                backend.get_display_settings(),
            ),
        ),
    ],
)
def test_simulator_fault_injection(fault: str, expected: type[Exception], call) -> None:
    backend = SimulatorBackend(faults=SimulatorFaults(**{fault: True}))
    with pytest.raises(expected):
        call(backend)


def test_simulator_file_export_and_settings_faults(tmp_path) -> None:
    export_backend = SimulatorBackend(faults=SimulatorFaults(fail_file_export=True))
    export_backend.connect("SIM::RESOURCE::INSTR")
    with pytest.raises(FileOperationError):
        export_backend.save_screen_png(tmp_path / "capture.png")

    settings_backend = SimulatorBackend(faults=SimulatorFaults(fail_settings_files=True))
    settings_backend.connect("SIM::RESOURCE::INSTR")
    settings_path = tmp_path / "setup.json"
    with pytest.raises(SettingsFileError):
        settings_backend.save_scope_settings(settings_path)
    with pytest.raises(SettingsFileError):
        settings_backend.apply_scope_settings(settings_path)


def test_simulator_failed_disconnect_clears_state_first() -> None:
    backend = SimulatorBackend(faults=SimulatorFaults(fail_disconnect=True))
    backend.connect("SIM::RESOURCE::INSTR")
    with pytest.raises(ConnectionFailedError):
        backend.disconnect()
    assert not backend.connected
    with pytest.raises(NotConnectedError):
        backend.query_identity()
