from __future__ import annotations

import json

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from tests.backend_contract_cases import PNG_SIGNATURE


def test_file_page_saves_files_and_restores_settings(tmp_path, qtbot) -> None:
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
    file_page = window.file_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(5).text() == "File"
    window.navigation.setCurrentRow(5)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: file_page.save_png_button.isEnabled(), timeout=3000)

    output_folder = tmp_path / "out"
    file_page.output_folder.setText(str(output_folder))
    qtbot.mouseClick(file_page.refresh_paths_button, Qt.MouseButton.LeftButton)
    assert file_page.png_path.text().startswith(str(output_folder))
    assert file_page.csv_path.text().startswith(str(output_folder))
    assert file_page.settings_path.text().startswith(str(output_folder))

    png_path = tmp_path / "capture.png"
    file_page.png_path.setText(str(png_path))
    qtbot.mouseClick(file_page.save_png_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: png_path.exists(), timeout=3000)
    qtbot.waitUntil(lambda: not file_page.busy, timeout=3000)
    assert png_path.read_bytes().startswith(PNG_SIGNATURE)

    csv_path = tmp_path / "waveforms.csv"
    file_page.csv_path.setText(str(csv_path))
    qtbot.mouseClick(file_page.save_csv_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: csv_path.exists(), timeout=3000)
    qtbot.waitUntil(lambda: not file_page.busy, timeout=3000)
    assert csv_path.read_text(encoding="utf-8").strip()

    settings_path = tmp_path / "setup.json"
    file_page.settings_path.setText(str(settings_path))
    qtbot.mouseClick(file_page.save_settings_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: settings_path.exists(), timeout=3000)
    qtbot.waitUntil(lambda: not file_page.busy, timeout=3000)
    payload = json.loads(settings_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1

    file_page.restore_path.setText(str(settings_path))
    file_page.confirm_restore.setChecked(True)
    qtbot.mouseClick(file_page.restore_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: file_page.last_restore_result is not None, timeout=3000)
    qtbot.waitUntil(lambda: not file_page.busy, timeout=3000)
    assert file_page.last_restore_result.instrument
    assert file_page.last_restore_result.schema_version == 1

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not file_page.busy, timeout=3000)
    assert not file_page.save_png_button.isEnabled()
    assert not file_page.restore_button.isEnabled()
