from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_measurement_page_reads_applies_reads_value_and_disables(tmp_path, qtbot) -> None:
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
    measurement = window.measurement_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(3).text() == "Measurement"
    window.navigation.setCurrentRow(3)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: measurement.read_all_button.isEnabled(), timeout=3000)

    measurement.slot.setValue(2)
    measurement.measurement_type.setCurrentText("MAXIMUM")
    measurement.source1.setCurrentText("CH1")
    qtbot.mouseClick(measurement.apply_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_measurement_setup(2).enabled is True,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)
    assert measurement.table.item(1, 1).text() == "ON"
    assert measurement.table.item(1, 2).text() == "MAXIMUM"
    assert measurement.table.item(1, 3).text() == "CH1"

    qtbot.mouseClick(measurement.read_all_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)
    assert measurement.table.item(1, 1).text() == "ON"

    expected_value = backend.read_measurement(2).raw_value
    measurement.table.item(1, 5).setText("stale")
    qtbot.mouseClick(measurement.read_value_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: measurement.table.item(1, 5).text() == expected_value,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)

    qtbot.mouseClick(measurement.disable_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_measurement_setup(2).enabled is False,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)
    assert measurement.table.item(1, 1).text() == "OFF"

    measurement.slot.setValue(4)
    measurement.measurement_type.setCurrentText("FREQUENCY")
    measurement.source1.setCurrentText("CH2")
    qtbot.mouseClick(measurement.apply_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_measurement_setup(4).enabled is True,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)

    qtbot.mouseClick(measurement.disable_all_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: all(not setup.enabled for setup in backend.get_all_measurement_setups()),
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)
    assert measurement.table.item(0, 1).text() == "OFF"
    assert measurement.table.item(3, 1).text() == "OFF"

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not measurement.busy, timeout=3000)
    assert not measurement.read_all_button.isEnabled()
    assert not measurement.apply_button.isEnabled()
