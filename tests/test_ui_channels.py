from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_channels_page_labels_and_configuration(tmp_path, qtbot) -> None:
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
    channels = window.channels_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(2).text() == "Channels"
    window.navigation.setCurrentRow(2)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: channels.read_labels_button.isEnabled(), timeout=3000)

    channels.channel_labels[1].setText("Probe A")
    channels.channel_labels[2].setText("Trigger")
    qtbot.mouseClick(channels.apply_labels_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.get_channel_label(1) == "Probe A", timeout=3000)
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)
    assert backend.get_channel_label(2) == "Trigger"

    channels.channel_labels[1].setText("stale")
    qtbot.mouseClick(channels.read_labels_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: channels.channel_labels[1].text() == "Probe A", timeout=3000)
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)

    channels.config_channel.setValue(3)
    channels.config_display.setChecked(False)
    channels.config_scale.setText("0.5")
    channels.config_coupling.setCurrentText("AC")
    channels.config_invert.setChecked(True)
    channels.config_probe_gain.setText("10")
    qtbot.mouseClick(channels.apply_config_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_channel_configuration(3).display is False,
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)
    assert channels.config_display.isChecked() is False
    assert channels.config_scale.text() == "0.5"
    assert channels.config_coupling.currentText() == "AC"
    assert channels.config_invert.isChecked() is True
    assert channels.config_probe_gain.text() == "10"

    channels.config_display.setChecked(True)
    channels.config_scale.setText("9.9")
    qtbot.mouseClick(channels.read_config_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: channels.config_scale.text() == "0.5", timeout=3000)
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)
    assert channels.config_display.isChecked() is False

    channels.math_display.setChecked(True)
    channels.math_define.setText("CH1-CH2")
    channels.math_scale.setText("0.2")
    channels.math_position.setText("0.5")
    qtbot.mouseClick(channels.apply_math_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(
        lambda: backend.get_math_configuration().define == "CH1-CH2",
        timeout=3000,
    )
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)
    assert channels.math_display.isChecked() is True
    assert channels.math_scale.text() == "0.2"
    assert channels.math_position.text() == "0.5"

    channels.math_define.setText("stale")
    qtbot.mouseClick(channels.read_math_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: channels.math_define.text() == "CH1-CH2", timeout=3000)
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not channels.busy, timeout=3000)
    assert not channels.read_labels_button.isEnabled()
    assert not channels.config_scale.isEnabled()
