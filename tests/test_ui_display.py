from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_display_page_reads_applies_and_clears_message(tmp_path, qtbot) -> None:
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
    display = window.display_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(6).text() == "Display"
    window.navigation.setCurrentRow(6)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: display.read_button.isEnabled(), timeout=3000)

    qtbot.mouseClick(display.read_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: display.backlight.text() == "100", timeout=3000)
    qtbot.waitUntil(lambda: not display.busy, timeout=3000)
    assert display.waveform_intensity.text() == "100"
    assert display.graticule_intensity.text() == "50"
    assert display.persistence.currentText() == "AUTO"
    assert display.message_text.text() == ""

    display.backlight.setText("80")
    display.waveform_intensity.setText("70")
    display.graticule_intensity.setText("60")
    display.persistence.setCurrentText("INFINITE")
    display.message_text.setText("Boundary test")
    display.message_state.setChecked(True)
    qtbot.mouseClick(display.apply_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_display_settings().backlight == "80",
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not display.busy, timeout=3000)
    assert display.waveform_intensity.text() == "70"
    assert display.persistence.currentText() == "INFINITE"
    assert display.message_text.text() == "Boundary test"
    assert display.message_state.isChecked() is True

    qtbot.mouseClick(display.clear_message_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_display_settings().message_state is False,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not display.busy, timeout=3000)
    assert display.message_text.text() == ""
    assert display.message_state.isChecked() is False

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not display.busy, timeout=3000)
    assert not display.read_button.isEnabled()
    assert not display.apply_button.isEnabled()
