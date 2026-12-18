from __future__ import annotations

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.scientific_export import import_scientific_dataset


def test_scientific_export_page_exports_npz(tmp_path, qtbot) -> None:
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
    export = window.scientific_export_page

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(8).text() == "Export"
    window.navigation.setCurrentRow(8)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    qtbot.waitUntil(lambda: export.export_button.isEnabled(), timeout=3000)

    export.points_combo.setCurrentIndex(1)
    export.path.setText(str(tmp_path / "export.npz"))
    qtbot.mouseClick(export.export_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: export.last_result is not None, timeout=5000)
    qtbot.waitUntil(lambda: not export.busy, timeout=3000)
    result = export.last_result
    assert result is not None
    assert result.trace_count == 4
    assert result.path.exists()
    imported = import_scientific_dataset(result.path)
    assert len(imported.dataset.waveforms) == 4

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not export.busy, timeout=3000)
    assert not export.export_button.isEnabled()
