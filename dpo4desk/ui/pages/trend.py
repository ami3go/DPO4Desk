"""Measurement trend page for the DPO4Desk shell."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...backend import ConnectionFailedError, NotConnectedError, ScopeBackend
from ...workflows.measurement_logging import MeasurementLogResult, append_measurement_row
from ...workflows.trend import MeasurementTrendModel
from ..widgets import TrendPlotWidget
from ..workers import BackendTaskRunner

_WINDOW_CHOICES: tuple[tuple[str, float | None], ...] = (
    ("All", None),
    ("1 min", 60.0),
    ("10 min", 600.0),
    ("1 h", 3600.0),
)


class TrendPage(QWidget):
    """Poll selected MEAS slots into a bounded, spike-preserving trend model."""

    status_message = Signal(str)

    def __init__(
        self,
        backend: ScopeBackend,
        runner: BackendTaskRunner,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend
        self.runner = runner
        self._closed = False
        self._connected = bool(backend.connected)
        self._poll_in_flight = False
        self._skipped_ticks = 0
        self._accepted_batches = 0
        self._last_model_update_ms = 0.0
        self._log_path: Path | None = None
        self._log_started_utc: datetime | None = None
        self._last_log_error = ""
        self._model = MeasurementTrendModel()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll_once)
        self._build_ui()
        self._update_controls()

    @property
    def model(self) -> MeasurementTrendModel:
        return self._model

    @property
    def running(self) -> bool:
        return self._timer.isActive()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        hint = QLabel(
            "Poll selected MEAS slots through the shared backend worker. While one poll "
            "is active, later timer ticks are counted and skipped."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        slot_group = QGroupBox("MEAS slots")
        slot_layout = QGridLayout(slot_group)
        self.slot_checks: list[QCheckBox] = []
        for index in range(8):
            check = QCheckBox(f"MEAS{index + 1}")
            check.setChecked(index == 0)
            self.slot_checks.append(check)
            slot_layout.addWidget(check, index // 4, index % 4)
        layout.addWidget(slot_group)

        controls_group = QGroupBox("Trend controls")
        controls_form = QFormLayout(controls_group)
        self.interval_combo = QComboBox()
        for label, milliseconds in (
            ("250 ms", 250),
            ("500 ms", 500),
            ("1 s", 1000),
            ("2 s", 2000),
            ("5 s", 5000),
        ):
            self.interval_combo.addItem(label, milliseconds)
        self.interval_combo.setCurrentIndex(2)
        controls_form.addRow("Poll", self.interval_combo)

        self.capacity_combo = QComboBox()
        for count in (1_000, 10_000, 100_000):
            self.capacity_combo.addItem(f"{count:,}", count)
        self.capacity_combo.setCurrentIndex(2)
        controls_form.addRow("Capacity", self.capacity_combo)

        self.render_combo = QComboBox()
        for count in (500, 1_000, 2_000, 5_000):
            self.render_combo.addItem(f"{count:,}", count)
        self.render_combo.setCurrentIndex(2)
        controls_form.addRow("Render points", self.render_combo)

        self.window_combo = QComboBox()
        for label, seconds in _WINDOW_CHOICES:
            self.window_combo.addItem(label, seconds)
        controls_form.addRow("Window", self.window_combo)

        logging_row = QHBoxLayout()
        self.log_checkbox = QCheckBox("Log to CSV")
        logging_row.addWidget(self.log_checkbox)
        self.log_path = QLineEdit()
        self.log_path.setPlaceholderText("Measurement trend CSV path")
        logging_row.addWidget(self.log_path, 1)
        self.choose_log_button = QPushButton("Choose…")
        self.choose_log_button.clicked.connect(self._choose_log_path)
        logging_row.addWidget(self.choose_log_button)
        controls_form.addRow("CSV logging", logging_row)

        actions = QHBoxLayout()
        self.start_button = QPushButton("Start Trend")
        self.start_button.clicked.connect(self.start)
        actions.addWidget(self.start_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop)
        actions.addWidget(self.stop_button)
        self.clear_button = QPushButton("Clear")
        self.clear_button.clicked.connect(self.clear)
        actions.addWidget(self.clear_button)
        self.freeze_checkbox = QCheckBox("Freeze display")
        self.freeze_checkbox.toggled.connect(self._freeze_toggled)
        actions.addWidget(self.freeze_checkbox)
        actions.addStretch(1)
        controls_form.addRow(actions)
        layout.addWidget(controls_group)

        self.plot = TrendPlotWidget(self._model, self)
        layout.addWidget(self.plot, 1)
        self.status_label = QLabel("Stopped — 0 samples")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.interval_combo.currentIndexChanged.connect(self._interval_changed)
        self.capacity_combo.currentIndexChanged.connect(self._capacity_changed)
        self.render_combo.currentIndexChanged.connect(self._render_changed)
        self.window_combo.currentIndexChanged.connect(self._window_changed)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self.stop()
        elif not was_connected:
            self._set_status("Connected; start the trend when ready.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._timer.stop()

    def _selected_slots(self) -> tuple[int, ...]:
        return tuple(index + 1 for index, check in enumerate(self.slot_checks) if check.isChecked())

    def start(self) -> None:
        if self._closed or not self._connected:
            return
        slots = self._selected_slots()
        if not slots:
            self._set_status("Select at least one MEAS slot", error=True)
            return
        if self.log_checkbox.isChecked():
            text = self.log_path.text().strip()
            if not text:
                self._set_status("Choose a CSV file or disable Log to CSV", error=True)
                return
            self._log_path = Path(text).expanduser()
            self._log_started_utc = datetime.now(timezone.utc)
        else:
            self._log_path = None
            self._log_started_utc = None
        self._last_log_error = ""
        self._timer.start(int(self.interval_combo.currentData()))
        self._update_controls()
        self._poll_once()

    def stop(self) -> None:
        self._timer.stop()
        self._log_started_utc = None
        self._update_controls()
        self._update_status(prefix="Stopped")

    def clear(self) -> None:
        self._model.clear()
        self._accepted_batches = 0
        self._skipped_ticks = 0
        self._last_model_update_ms = 0.0
        if self.plot.is_frozen:
            self.plot.set_frozen(True)
        self.plot.update()
        self._update_status(prefix="Running" if self._timer.isActive() else "Stopped")

    def _choose_log_path(self) -> None:
        selected, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Measurement trend CSV log",
            self.log_path.text().strip() or "measurement_trend.csv",
            "CSV files (*.csv);;All files (*)",
        )
        if selected:
            self.log_path.setText(selected)

    def _freeze_toggled(self, frozen: bool) -> None:
        self.plot.set_frozen(frozen)

    def _window_changed(self) -> None:
        self.plot.set_window(self.window_combo.currentData())
        if self.plot.is_frozen:
            self.plot.set_frozen(True)

    def _interval_changed(self) -> None:
        if self._timer.isActive():
            self._timer.setInterval(int(self.interval_combo.currentData()))

    def _capacity_changed(self) -> None:
        was_running = self._timer.isActive()
        self._model = MeasurementTrendModel(int(self.capacity_combo.currentData()))
        self.plot.set_model(self._model)
        self._accepted_batches = 0
        self._skipped_ticks = 0
        self.plot.update()
        self._update_status(prefix="Running" if was_running else "Stopped")

    def _render_changed(self) -> None:
        self.plot.set_render_points(int(self.render_combo.currentData()))

    @staticmethod
    def _parse_measurement_value(value: object) -> float:
        token = str(value).strip().split()[-1]
        number = float(token)
        if not math.isfinite(number):
            raise ValueError("measurement is not finite")
        return number

    def _poll_once(self) -> None:
        if self._closed or not self._connected:
            self.stop()
            return
        if self._poll_in_flight:
            self._skipped_ticks += 1
            self._update_status(prefix="Running")
            return
        slots = self._selected_slots()
        if not slots:
            self.stop()
            self._set_status("Stopped — select at least one MEAS slot", error=True)
            return
        self._poll_in_flight = True
        requested_at = time.perf_counter()
        log_path = self._log_path if self._log_started_utc is not None else None
        log_started = self._log_started_utc

        def operation() -> MeasurementLogResult:
            if log_path is not None and log_started is not None:
                return append_measurement_row(
                    self.backend,
                    log_path,
                    slots,
                    run_started_utc=log_started,
                )
            values: dict[int, str] = {}
            for slot in slots:
                try:
                    values[slot] = self.backend.read_measurement(slot).raw_value
                except (ConnectionFailedError, NotConnectedError):
                    raise
                except Exception:  # noqa: BLE001 - per-slot read failures become gaps.
                    values[slot] = ""
            return MeasurementLogResult(csv_path=None, values=values)

        def success(result: object) -> None:
            self._poll_success(result, requested_at)

        def failure(error: BaseException) -> None:
            self._poll_failure(error)

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._poll_in_flight = False
            self._set_status(f"Trend poll failed: {exc}", error=True)

    def _poll_success(self, result: object, requested_at: float) -> None:
        self._poll_in_flight = False
        if self._closed or not self._connected:
            return
        update_started = time.perf_counter()
        accepted: dict[str, float] = {}
        if isinstance(result, MeasurementLogResult):
            self._last_log_error = result.error
            values = result.values
        else:
            values = {}
        for slot, raw_value in values.items():
            try:
                accepted[f"MEAS{slot}"] = self._parse_measurement_value(raw_value)
            except (ValueError, TypeError, IndexError):
                continue
        if accepted:
            self._model.append_many(accepted, timestamp_s=time.time())
            self._accepted_batches += 1
        self._last_model_update_ms = (time.perf_counter() - update_started) * 1000.0
        self.plot.update()
        latency_ms = (time.perf_counter() - requested_at) * 1000.0
        self._update_status(
            prefix="Running" if self._timer.isActive() else "Stopped",
            poll_latency_ms=latency_ms,
        )

    def _poll_failure(self, error: BaseException) -> None:
        self._poll_in_flight = False
        if self._closed:
            return
        self._set_status(f"Trend poll failed: {error}", error=True)

    def _update_status(
        self,
        *,
        prefix: str,
        poll_latency_ms: float | None = None,
    ) -> None:
        parts = [
            prefix,
            f"stored {self._model.total_stored_samples:,} samples",
            f"batches {self._accepted_batches:,}",
            f"skipped ticks {self._skipped_ticks:,}",
            f"model update {self._last_model_update_ms:.3f} ms",
        ]
        if poll_latency_ms is not None:
            parts.append(f"poll {poll_latency_ms:.1f} ms")
        if self._log_started_utc is not None and self._log_path is not None:
            parts.append(
                f"CSV log error: {self._last_log_error}" if self._last_log_error else "logging CSV"
            )
        self._set_status(" — ".join(parts))

    def _update_controls(self) -> None:
        connected = self._connected and not self._closed
        running = self._timer.isActive()
        self.start_button.setEnabled(connected and not running)
        self.stop_button.setEnabled(connected and running)
        self.clear_button.setEnabled(connected)
        self.freeze_checkbox.setEnabled(connected)
        self.interval_combo.setEnabled(connected)
        self.capacity_combo.setEnabled(connected)
        self.render_combo.setEnabled(connected)
        self.window_combo.setEnabled(connected)
        for check in self.slot_checks:
            check.setEnabled(connected and not running)
        for widget in (self.log_checkbox, self.log_path, self.choose_log_button):
            widget.setEnabled(connected and not running)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["TrendPage"]
