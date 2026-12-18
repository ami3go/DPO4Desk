from __future__ import annotations

from PySide6.QtCore import Qt, QThread

from dpo4desk.backend import SimulatorBackend
from dpo4desk.preferences import GuiPreferences, load_preferences
from dpo4desk.ui import MainWindow
from dpo4desk.ui.workers import BackendTaskRunner


def test_connection_page_connects_to_simulator_and_captures_screen(tmp_path, qtbot) -> None:
    backend = SimulatorBackend()
    window = MainWindow(
        backend,
        backend_name="simulator",
        preferences_path=tmp_path / "preferences.json",
        persist_preferences=False,
    )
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


def test_window_applies_and_persists_connection_preferences(tmp_path, qtbot) -> None:
    path = tmp_path / "preferences.json"
    backend = SimulatorBackend()
    window = MainWindow(
        backend,
        backend_name="simulator",
        preferences=GuiPreferences(
            timeout_ms="5000",
            visa_resource="USB0::TEST::INSTR",
            ethernet_host="192.0.2.5",
            ethernet_port="5025",
            ethernet_protocol="Raw SOCKET",
        ),
        preferences_path=path,
    )
    qtbot.addWidget(window)
    window.show()
    page = window.connection_page

    qtbot.waitUntil(lambda: page.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not page._busy, timeout=3000)
    assert page.timeout.value() == 5000
    assert page.eth_host.text() == "192.0.2.5"
    assert page.eth_port.value() == 5025
    assert page.eth_protocol.currentText() == "Raw SOCKET"
    assert page.resource.currentText() == "USB0::TEST::INSTR"

    page.resource.setEditText("USB0::0x0699::0x0401::SIM0001::INSTR")
    page.timeout.setValue(7000)
    window.close()

    loaded = load_preferences(path)
    assert loaded.visa_resource == "USB0::0x0699::0x0401::SIM0001::INSTR"
    assert loaded.timeout_ms == "7000"
    assert loaded.ethernet_host == "192.0.2.5"
    assert loaded.ethernet_port == "5025"
    assert loaded.ethernet_protocol == "Raw SOCKET"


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
