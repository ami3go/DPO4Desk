#!/usr/bin/env python3
"""Render README screenshots from the simulator backend in an offscreen Qt session.

Usage: python scripts/capture_screenshots.py [OUTPUT_DIR]   (default: docs/screenshots)

Captured pages: Connection, Acquisition, Channels and Live View. Measurement and Trend are
left out on purpose: the simulator returns static measurement values, so they render empty.

Only the deterministic ``SimulatorBackend`` is used: no VISA, network or instrument is
touched, so the images show simulated data, never a physical measurement. Preferences are
written to a temporary directory, not the user's configuration.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1280, 800)


def _pump(app: QApplication, seconds: float = 0.0) -> None:
    end = time.monotonic() + seconds
    app.processEvents()
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def _wait(app: QApplication, condition: Callable[[], bool], what: str, timeout: float = 8.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if condition():
            return
        time.sleep(0.01)
    raise SystemExit(f"timed out waiting for {what}")


def _save(app: QApplication, window: MainWindow, out: Path, name: str, page: str) -> None:
    for row in range(window.navigation.count()):
        if window.navigation.item(row).text() == page:
            window.navigation.setCurrentRow(row)
            break
    else:
        raise SystemExit(f"unknown page: {page}")
    _pump(app, 0.3)
    target = out / f"{name}.png"
    if not window.grab().save(str(target)):
        raise SystemExit(f"could not write {target}")
    print(f"wrote {target.relative_to(ROOT) if target.is_relative_to(ROOT) else target}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]).resolve() if argv else ROOT / "docs" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(["dpo4desk-screenshots"])
    with tempfile.TemporaryDirectory() as tmp:
        backend = SimulatorBackend()
        window = MainWindow(
            backend,
            backend_name="simulator",
            preferences_path=Path(tmp) / "preferences.json",
            persist_preferences=False,
        )
        window.resize(*SIZE)
        window.show()
        conn = window.connection_page
        _wait(app, lambda: conn.resource.count() > 0 and not conn._busy, "resource list")
        conn.connect_button.click()
        _wait(app, lambda: backend.connected and not conn._busy, "simulator connection")
        conn.capture_button.click()
        _wait(app, lambda: not conn._busy, "screen capture")
        _pump(app, 0.4)
        _save(app, window, out, "01-connection", "Connection")

        acq = window.acquisition_page
        _wait(app, lambda: not acq.busy, "acquisition idle")
        acq.read_button.click()
        _wait(app, lambda: not acq.busy, "waveform read")
        _pump(app, 0.4)
        _save(app, window, out, "02-acquisition", "Acquisition")

        ch = window.channels_page
        ch.read_config_button.click()
        _pump(app, 0.6)
        _save(app, window, out, "03-channels", "Channels")

        live = window.live_view_page
        live.start_button.click()
        _pump(app, 2.5)
        _save(app, window, out, "04-live-view", "Live View")
        live.stop_button.click()
        _pump(app, 0.4)

        window.close()
        _pump(app, 0.2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
