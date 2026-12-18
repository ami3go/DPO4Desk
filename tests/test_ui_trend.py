from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import MeasurementConfiguration, SimulatorBackend
from dpo4desk.ui import MainWindow


def test_trend_page_polls_measurements_and_writes_csv(tmp_path, qtbot) -> None:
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
    trend = window.trend_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(7).text() == "Trend"
    window.navigation.setCurrentRow(7)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    backend.configure_measurement(
        MeasurementConfiguration(slot=1, measurement_type="MAXIMUM", source1="CH1")
    )
    qtbot.waitUntil(lambda: trend.start_button.isEnabled(), timeout=3000)

    trend.interval_combo.setCurrentIndex(0)
    qtbot.mouseClick(trend.start_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: trend.model.total_stored_samples > 0, timeout=3000)
    assert trend.running
    assert trend.model.series_names == ("MEAS1",)
    qtbot.mouseClick(trend.stop_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not trend.running, timeout=3000)

    csv_path = tmp_path / "trend.csv"
    trend.log_path.setText(str(csv_path))
    trend.log_checkbox.setChecked(True)
    qtbot.mouseClick(trend.start_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: csv_path.exists(), timeout=3000)
    qtbot.waitUntil(
        lambda: len(csv_path.read_text(encoding="utf-8").splitlines()) >= 2,
        timeout=3000,
    )
    qtbot.mouseClick(trend.stop_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not trend.running, timeout=3000)
    header = csv_path.read_text(encoding="utf-8").splitlines()[0]
    assert header.startswith("utc_timestamp,local_timestamp,elapsed_s,MEAS1")

    qtbot.mouseClick(trend.clear_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: trend.model.total_stored_samples == 0, timeout=3000)

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not trend.running, timeout=3000)
    assert not trend.start_button.isEnabled()
