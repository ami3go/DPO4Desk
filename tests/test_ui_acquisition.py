from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_acquisition_page_controls_and_waveform(tmp_path, qtbot) -> None:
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
    acquisition = window.acquisition_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(1).text() == "Acquisition"
    window.navigation.setCurrentRow(1)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: acquisition.refresh_state_button.isEnabled(), timeout=3000)
    qtbot.waitUntil(lambda: acquisition.state_label.text() != "Disconnected", timeout=3000)
    qtbot.waitUntil(lambda: not acquisition.busy, timeout=3000)
    assert acquisition.state_label.text() == "Stopped"

    qtbot.mouseClick(acquisition.run_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.acquisition_running(), timeout=3000)
    qtbot.waitUntil(lambda: not acquisition.busy, timeout=3000)
    assert acquisition.state_label.text() == "Running"

    qtbot.mouseClick(acquisition.stop_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.acquisition_running(), timeout=3000)
    qtbot.waitUntil(lambda: not acquisition.busy, timeout=3000)
    assert acquisition.state_label.text() == "Stopped"

    acquisition.channel.setValue(2)
    acquisition.points.setValue(128)
    qtbot.mouseClick(acquisition.read_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: acquisition.last_trace is not None, timeout=3000)
    qtbot.waitUntil(lambda: not acquisition.busy, timeout=3000)
    assert acquisition.last_trace is not None
    assert acquisition.last_trace.source == "CH2"
    assert acquisition.last_trace.sample_count == 128
    assert acquisition.plot.point_count == 128
    assert "CH2" in acquisition.metadata_label.text()

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not acquisition.busy, timeout=3000)
    assert not acquisition.read_button.isEnabled()
    assert not acquisition.plot.has_waveform
    assert acquisition.state_label.text() == "Disconnected"
