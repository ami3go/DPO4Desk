"""DPO4Desk desktop application entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise SystemExit(
            f"PySide6 could not be imported ({exc}). PySide6 is a required dependency of "
            "dpo4desk; reinstall the package (pip install --force-reinstall dpo4desk) or fix "
            "the Qt installation."
        ) from exc

    from .backend import SimulatorBackend, TektronixDriverBackend
    from .ui import MainWindow

    parser = argparse.ArgumentParser(
        prog="dpo4desk",
        description="Standalone PySide6 application for Tektronix DPO4000-family scopes.",
    )
    parser.add_argument(
        "--simulator",
        action="store_true",
        help="Use the deterministic offline backend instead of the real driver.",
    )
    parser.add_argument(
        "--startup-check",
        action="store_true",
        help="Exit shortly after showing the window (used by offscreen smoke tests).",
    )
    args, qt_args = parser.parse_known_args(list(argv) if argv is not None else sys.argv[1:])
    app = QApplication([sys.argv[0] if argv is None else "dpo4desk", *qt_args])

    if args.simulator:
        backend = SimulatorBackend()
        backend_name = "simulator"
    else:
        backend = TektronixDriverBackend()
        backend_name = "dpo4000-utils"

    window = MainWindow(backend, backend_name=backend_name)
    window.show()
    if args.startup_check:
        QTimer.singleShot(2500, app.quit)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
