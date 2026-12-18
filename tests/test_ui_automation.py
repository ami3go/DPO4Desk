from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import MeasurementConfiguration, SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.automation import AutomationState


def test_automation_page_runs_once_and_controls_state(tmp_path, qtbot) -> None:
    backend = SimulatorBackend()
    window = MainWindow(
        backend,
        backend_name="simulator",
        preferences_path=tmp_path / "preferences.json",
        persist_preferences=False,
    )
    qtbot.addWidget(window)
    window.show()
    connection = window.connection_page
    automation = window.automation_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(11).text() == "Automation"
    window.navigation.setCurrentRow(11)
    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)

    automation.output_folder.setText(str(tmp_path))
    automation.prefix.setText("auto")
    qtbot.mouseClick(automation.run_once_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: automation.last_capture_path is not None, timeout=5000)
    qtbot.waitUntil(lambda: not automation.controller.busy, timeout=3000)
    capture = automation.last_capture_path
    assert capture is not None
    assert capture.exists()
    assert capture.suffix == ".png"

    automation.interval_value.setValue(1.0)
    automation.interval_unit.setCurrentText("seconds")
    qtbot.mouseClick(automation.start_button, Qt.MouseButton.LeftButton)
    assert automation.controller.state is AutomationState.RUNNING
    qtbot.mouseClick(automation.pause_button, Qt.MouseButton.LeftButton)
    assert automation.controller.state is AutomationState.PAUSED
    qtbot.mouseClick(automation.pause_button, Qt.MouseButton.LeftButton)
    assert automation.controller.state is AutomationState.RUNNING
    qtbot.mouseClick(automation.stop_button, Qt.MouseButton.LeftButton)
    assert automation.controller.state is AutomationState.IDLE

    qtbot.mouseClick(automation.waveform_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: automation.last_csv is not None, timeout=5000)
    csv_path = automation.last_csv
    assert csv_path is not None
    assert csv_path.exists()
    assert "CH1_V" in csv_path.read_text(encoding="utf-8")

    backend.configure_measurement(
        MeasurementConfiguration(
            slot=1,
            measurement_type="MAXIMUM",
            source1="CH1",
        )
    )
    automation.conditional_slot.setValue(1)
    automation.conditional_operator.setCurrentText(">")
    automation.conditional_threshold.setValue(0.0)
    automation.conditional_action.setCurrentIndex(0)
    qtbot.mouseClick(automation.poll_condition_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: automation.last_conditional is not None, timeout=5000)
    conditional = automation.last_conditional
    assert conditional is not None
    assert conditional.evaluation.fire is True
    assert conditional.captured is True
    assert conditional.artifacts is not None
    assert conditional.artifacts.image_path is not None
    assert conditional.artifacts.image_path.exists()

    automation.burst_count.setValue(2)
    automation.burst_delay.setValue(0.0)
    automation.burst_action.setCurrentIndex(0)
    automation.burst_single.setChecked(False)
    qtbot.mouseClick(automation.run_burst_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: automation.last_burst is not None, timeout=5000)
    burst = automation.last_burst
    assert burst is not None
    assert len(burst) == 2
    assert all(item.success for item in burst)
    for item in burst:
        assert item.artifacts is not None
        assert item.artifacts.image_path is not None
        assert item.artifacts.image_path.exists()

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    assert not automation.start_button.isEnabled()
