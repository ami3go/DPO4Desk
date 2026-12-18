from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.logger import LoggerState


def test_logger_page_captures_and_controls_session(tmp_path, qtbot) -> None:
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
    logger = window.logger_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(12).text() == "Logger"
    window.navigation.setCurrentRow(12)
    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)

    logger.output_folder.setText(str(tmp_path))
    logger.interval.setValue(0.2)
    qtbot.mouseClick(logger.start_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: logger.state is LoggerState.RUNNING, timeout=3000)
    qtbot.waitUntil(lambda: logger.last_file is not None, timeout=5000)

    assert logger.last_file is not None
    assert logger.last_file.exists()
    assert logger.last_file.suffix == ".csv"
    contents = logger.last_file.read_text(encoding="utf-8")
    assert "DPO4000_LOGGER_CSV" in contents
    assert "CH1" in contents

    qtbot.mouseClick(logger.pause_button, Qt.MouseButton.LeftButton)
    assert logger.state is LoggerState.PAUSED
    qtbot.mouseClick(logger.pause_button, Qt.MouseButton.LeftButton)
    assert logger.state is LoggerState.RUNNING
    qtbot.mouseClick(logger.stop_button, Qt.MouseButton.LeftButton)
    assert logger.state is LoggerState.IDLE
    qtbot.waitUntil(lambda: logger.start_button.isEnabled(), timeout=5000)

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    assert not logger.start_button.isEnabled()
