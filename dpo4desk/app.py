"""DPO4Desk desktop application entry point."""

from __future__ import annotations

import sys


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication, QLabel, QMainWindow
    except ImportError as exc:
        raise SystemExit("Install the GUI dependencies with pip install -e '.[dev]'.") from exc

    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("DPO4Desk")
    window.resize(1100, 700)
    label = QLabel(
        "DPO4Desk GUI extraction has started. The existing PySide6 interface "
        "is being migrated in vertical slices."
    )
    label.setMargin(24)
    window.setCentralWidget(label)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
