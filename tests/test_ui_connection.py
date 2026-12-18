from __future__ import annotations

from PySide6.QtCore import Qt, QThread

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.ui.workers import BackendTaskRunner


def test_connection_page_connects_to_simulator_and_captures_screen(qtbot) -> None:
    backend = SimulatorBackend()
    window = MainWindow(backend, backend_name="simulator")
    qtbot.addWidget(window)
    window.show()
    page = window.connection_page

    qtbot.waitUntil(lambda: page.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not page._busy, timeout=3000)
    assert page.resource.currentText()

    qtbot.mouseClick(page.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not page._busy, timeout=3000)
    assert "DPO4054" in page.identity_label.text()
    assert page.capture_button.isEnabled()

    qtbot.mouseClick(page.capture_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not page.preview_label.pixmap().isNull(), timeout=3000)
    assert not page._busy

    qtbot.mouseClick(page.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not page._busy, timeout=3000)
    assert page.identity_label.text() == "Not connected"


def test_backend_task_runner_keeps_backend_work_off_gui_thread(qtbot) -> None:
    runner = BackendTaskRunner()
    gui_thread = QThread.currentThread()
    observations: list[tuple[bool, bool]] = []

    def operation() -> bool:
        return QThread.currentThread() is not gui_thread

    def success(result: object) -> None:
        observations.append((bool(result), QThread.currentThread() is gui_thread))

    runner.submit(operation, on_success=success, on_error=lambda error: None)
    qtbot.waitUntil(lambda: bool(observations), timeout=3000)
    assert observations == [(True, True)]
    assert runner.shutdown(2000)
