from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.live_stream import StreamState


def test_live_view_streams_and_controls_state(tmp_path, qtbot) -> None:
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
    live = window.live_view_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(13).text() == "Live View"
    window.navigation.setCurrentRow(13)
    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)

    live.render_points.setValue(500)
    qtbot.mouseClick(live.start_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: live.state is StreamState.RUNNING, timeout=3000)
    qtbot.waitUntil(lambda: live.plot.has_waveform, timeout=5000)

    qtbot.mouseClick(live.pause_button, Qt.MouseButton.LeftButton)
    assert live.state is StreamState.PAUSED
    qtbot.mouseClick(live.pause_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: live.state is StreamState.RUNNING, timeout=3000)
    qtbot.mouseClick(live.stop_button, Qt.MouseButton.LeftButton)
    assert live.state is StreamState.IDLE

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    assert not live.start_button.isEnabled()
