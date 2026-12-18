from __future__ import annotations

from PySide6.QtWidgets import QLabel

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow

EXPECTED_PAGES = (
    "Connection",
    "Acquisition",
    "Channels",
    "Measurement",
    "Trigger",
    "File",
    "Display",
    "Trend",
    "Export",
    "Recipe",
    "Evidence",
    "Automation",
    "Logger",
    "Live View",
    "Log",
)


def test_shell_has_all_composed_pages_without_placeholders(qtbot, tmp_path) -> None:
    window = MainWindow(
        SimulatorBackend(),
        backend_name="simulator",
        preferences_path=tmp_path / "preferences.json",
        persist_preferences=False,
    )
    qtbot.addWidget(window)
    titles = tuple(
        window.navigation.item(index).text() for index in range(window.navigation.count())
    )
    assert titles == EXPECTED_PAGES
    assert window.stack.count() == len(EXPECTED_PAGES)
    for label in window.findChildren(QLabel):
        assert "Not yet migrated" not in label.text()
