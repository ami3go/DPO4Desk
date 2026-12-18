from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_trigger_page_state_edge_configuration_and_horizontal_position(tmp_path, qtbot) -> None:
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
    trigger = window.trigger_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(4).text() == "Trigger"
    window.navigation.setCurrentRow(4)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: trigger.read_state_button.isEnabled(), timeout=3000)

    qtbot.mouseClick(trigger.read_state_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: trigger.state_label.text() == "AUTO", timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)

    qtbot.mouseClick(trigger.read_trigger_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: "Loaded edge trigger configuration" in trigger.status_label.text(),
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)

    trigger.mode.setCurrentText("NORMAL")
    trigger.source.setCurrentText("CH2")
    trigger.slope.setCurrentText("FALL")
    trigger.coupling.setCurrentText("AC")
    trigger.level.setText("0.5")
    qtbot.mouseClick(trigger.apply_edge_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_trigger_configuration().source == "CH2",
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)
    assert trigger.source.currentText() == "CH2"
    assert trigger.slope.currentText() == "FALL"
    assert trigger.coupling.currentText() == "AC"
    assert trigger.mode.currentText() == "NORMAL"
    assert trigger.level.text() == "0.5"
    assert trigger.state_label.text() == "AUTO"

    qtbot.mouseClick(trigger.read_position_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: trigger.horizontal_position.text() == "0", timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)

    trigger.horizontal_position.setText("1.25")
    qtbot.mouseClick(trigger.set_position_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.get_horizontal_position() == 1.25, timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)
    assert trigger.horizontal_position.text() == "1.25"

    qtbot.mouseClick(trigger.nudge_right_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.get_horizontal_position() == 1.35, timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)
    assert trigger.horizontal_position.text() == "1.35"

    qtbot.mouseClick(trigger.center_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.get_horizontal_position() == 0.0, timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)
    assert trigger.horizontal_position.text() == "0"

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not trigger.busy, timeout=3000)
    assert not trigger.read_state_button.isEnabled()
    assert not trigger.apply_edge_button.isEnabled()
