from __future__ import annotations

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow


def test_shell_applies_packaged_theme(qtbot, tmp_path) -> None:
    window = MainWindow(
        SimulatorBackend(),
        backend_name="simulator",
        preferences_path=tmp_path / "preferences.json",
        persist_preferences=False,
    )
    qtbot.addWidget(window)
    assert window.styleSheet()
    assert "QMainWindow" in window.styleSheet()
