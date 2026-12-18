"""Logger page for the DPO4Desk shell."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend
from ...config import resolve_output_folder
from ...preferences import GuiPreferences
from ...workflows.logger import (
    LoggerConfig,
    LoggerMode,
    LoggerOutputFormat,
    LoggerState,
    LoggerStatistics,
    capture_logger_record,
)
from ...workflows.logger.output import LoggerOutputSession
from ...workflows.recipe_target import BackendRecipeTarget
from ..workers import BackendTaskRunner


class LoggerPage(QWidget):
    """Start, pause and stop a backend-driven logger session."""

    status_message = Signal(str)

    def __init__(
        self,
        backend: ScopeBackend,
        runner: BackendTaskRunner,
        preferences: GuiPreferences | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend
        self.runner = runner
        self._preferences = preferences
        self._state = LoggerState.IDLE
        self._statistics = LoggerStatistics()
        self._config: LoggerConfig | None = None
        self._session: LoggerOutputSession | None = None
        self._close_event: threading.Event | None = None
        self._close_when_idle = False
        self._busy = False
        self._closed = False
        self._connected = bool(backend.connected)
        self._sequence = 0
        self.last_file: Path | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(False)
        self._timer.timeout.connect(self._on_timer)
        self._build_ui()
        self._refresh_status()
        self._update_controls()

    @property
    def state(self) -> LoggerState:
        return self._state

    @property
    def statistics(self) -> LoggerStatistics:
        return self._statistics

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        status_group = QGroupBox("Status")
        status_form = QFormLayout(status_group)
        self.state_label = QLabel("Idle")
        self.state_label.setObjectName("loggerState")
        self.statistics_label = QLabel("")
        self.statistics_label.setWordWrap(True)
        self.last_file_label = QLabel("No file yet")
        self.last_file_label.setWordWrap(True)
        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        status_form.addRow("State", self.state_label)
        status_form.addRow("Statistics", self.statistics_label)
        status_form.addRow("Last file", self.last_file_label)
        status_form.addRow("Last error", self.error_label)
        layout.addWidget(status_group)

        controls = QHBoxLayout()
        self.start_button = QPushButton("Start")
        self.start_button.clicked.connect(self.start)
        controls.addWidget(self.start_button)
        self.pause_button = QPushButton("Pause")
        self.pause_button.clicked.connect(self.toggle_pause)
        controls.addWidget(self.pause_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop)
        controls.addWidget(self.stop_button)
        controls.addStretch(1)
        layout.addLayout(controls)

        sources_group = QGroupBox("Sources")
        sources_form = QFormLayout(sources_group)
        self.mode_combo = QComboBox()
        for mode in (LoggerMode.WAVEFORM, LoggerMode.MEASUREMENTS, LoggerMode.MIXED):
            self.mode_combo.addItem(mode.value, mode)
        self.mode_combo.currentIndexChanged.connect(self._update_controls)
        sources_form.addRow("Mode", self.mode_combo)

        channel_row = QHBoxLayout()
        self.channel_checks: dict[str, QCheckBox] = {}
        for index in range(1, 5):
            source = f"CH{index}"
            check = QCheckBox(source)
            check.setChecked(index == 1)
            self.channel_checks[source] = check
            channel_row.addWidget(check)
        sources_form.addRow("Analog channels", channel_row)

        slot_row = QHBoxLayout()
        self.slot_checks: dict[int, QCheckBox] = {}
        for slot in range(1, 9):
            check = QCheckBox(f"MEAS{slot}")
            self.slot_checks[slot] = check
            slot_row.addWidget(check)
        sources_form.addRow("Measurements", slot_row)
        layout.addWidget(sources_group)

        acquisition_group = QGroupBox("Acquisition")
        acquisition_form = QFormLayout(acquisition_group)
        self.interval = QDoubleSpinBox()
        self.interval.setRange(0.1, 604800.0)
        self.interval.setDecimals(3)
        self.interval.setValue(1.0)
        self.interval.setSuffix(" s")
        acquisition_form.addRow("Record interval", self.interval)
        self.point_count = QSpinBox()
        self.point_count.setRange(0, 1_000_000)
        self.point_count.setSpecialValueText("Full scope record")
        self.point_count.setValue(0)
        acquisition_form.addRow("Point count", self.point_count)
        layout.addWidget(acquisition_group)

        output_group = QGroupBox("Output")
        output_form = QFormLayout(output_group)
        folder_row = QHBoxLayout()
        initial_folder = self._preferences.output_folder if self._preferences is not None else ""
        self.output_folder = QLineEdit(initial_folder)
        self.output_folder.setPlaceholderText("scope_gui_output")
        folder_row.addWidget(self.output_folder, 1)
        self.browse_button = QPushButton("Browse…")
        self.browse_button.clicked.connect(self._browse_folder)
        folder_row.addWidget(self.browse_button)
        output_form.addRow("Destination folder", folder_row)
        self.output_format = QComboBox()
        for fmt in (
            LoggerOutputFormat.CSV,
            LoggerOutputFormat.BINARY,
            LoggerOutputFormat.BOTH,
        ):
            self.output_format.addItem(fmt.value, fmt)
        output_form.addRow("Output format", self.output_format)
        layout.addWidget(output_group)

        self.status_label = QLabel("Ready")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self._state in {LoggerState.RUNNING, LoggerState.PAUSED}:
            self.stop()
            self._set_status("Disconnected; logger stopped", error=True)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._timer.stop()
        self._state = LoggerState.IDLE
        self._request_close_session()

        self._update_controls()

    def start(self) -> None:
        if self._closed or not self._connected or self._busy or self._session is not None:
            return
        if self._state in {LoggerState.RUNNING, LoggerState.PAUSED}:
            return
        try:
            config = self._build_config()
            root = (
                resolve_output_folder(
                    self.output_folder.text().strip(),
                    default_name="scope_gui_output",
                )
                / "logger"
            )
            session = LoggerOutputSession(
                root,
                self.output_format.currentData(),
                mode=config.mode,
                measurement_slots=config.measurement_slots,
            )
        except (OSError, ValueError) as exc:
            self._set_status(f"Logger could not start: {exc}", error=True)
            return
        self._config = config
        self._session = session
        self._close_event = threading.Event()
        self._close_when_idle = False
        self._statistics = LoggerStatistics(started_monotonic=time.monotonic())
        self._sequence = 0
        self.last_file = None
        self._state = LoggerState.RUNNING
        self._timer.start(max(1, round(config.interval_s * 1000.0)))
        self._set_status("Logger started")
        self._refresh_status()
        self._update_controls()
        QTimer.singleShot(0, self._on_timer)

    def toggle_pause(self) -> None:
        if self._state is LoggerState.RUNNING:
            self._state = LoggerState.PAUSED
            self._timer.stop()
            self._set_status("Logger paused")
        elif self._state is LoggerState.PAUSED:
            self._state = LoggerState.RUNNING
            if self._config is not None:
                self._timer.start(max(1, round(self._config.interval_s * 1000.0)))
            self._set_status("Logger resumed")
        else:
            return
        self._refresh_status()
        self._update_controls()

    def stop(self) -> None:
        self._timer.stop()
        was_active = self._state in {LoggerState.RUNNING, LoggerState.PAUSED}
        self._state = LoggerState.IDLE
        self._request_close_session()
        if was_active:
            self._set_status("Logger stopped")
        self._refresh_status()
        self._update_controls()

    def _on_timer(self) -> None:
        if self._state is not LoggerState.RUNNING or self._closed:
            return
        if self._busy:
            self._statistics.skipped += 1
            self._refresh_status()
            return
        config = self._config
        session = self._session
        close_event = self._close_event
        if config is None or session is None or close_event is None:
            return
        self._busy = True
        self._sequence += 1
        sequence = self._sequence
        target = BackendRecipeTarget(self.backend)

        def operation():
            record = capture_logger_record(target, config, sequence)
            if close_event.is_set():
                session.close()
            else:
                session.append(record)
            return session

        def success(result: object) -> None:
            self._busy = False
            if self._closed:
                self._close_session(session)
                return
            active_session = session
            self._statistics.records_captured += 1
            self._statistics.records_written = active_session.records_written
            if active_session.current_paths:
                self.last_file = active_session.current_paths[-1]
            self._statistics.last_error = ""
            self._set_status(f"Logger record {sequence} captured")
            if self._close_when_idle:
                self._close_session(session)
            self._refresh_status()
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._busy = False
            if not self._closed:
                self._statistics.failed += 1
                self._statistics.last_error = str(error)
                self._state = LoggerState.FAILED
                self._timer.stop()
                self._set_status(f"Logger failed: {error}", error=True)
            self._close_session(session)
            self._refresh_status()
            self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._busy = False
            self._statistics.failed += 1
            self._statistics.last_error = str(exc)
            self._state = LoggerState.FAILED
            self._set_status(f"Logger failed: {exc}", error=True)
            self._close_session(session)
            self._refresh_status()
            self._update_controls()

    def _request_close_session(self) -> None:
        if self._session is None:
            return
        if self._close_event is not None:
            self._close_event.set()
        self._close_when_idle = True
        if not self._busy:
            self._close_session(self._session)

    def _close_session(self, session: LoggerOutputSession) -> None:
        if self._session is not session:
            return
        try:
            session.close()
        finally:
            self._session = None
            self._close_event = None
            self._close_when_idle = False

    def _build_config(self) -> LoggerConfig:
        mode = self.mode_combo.currentData()
        if not isinstance(mode, LoggerMode):
            mode = LoggerMode(mode)
        selected_channels = tuple(
            source for source, check in self.channel_checks.items() if check.isChecked()
        )
        selected_slots = tuple(
            slot for slot, check in self.slot_checks.items() if check.isChecked()
        )
        point_count = int(self.point_count.value())
        return LoggerConfig(
            mode=mode,
            interval_s=float(self.interval.value()),
            waveform_sources=selected_channels if mode is not LoggerMode.MEASUREMENTS else (),
            measurement_slots=selected_slots if mode is not LoggerMode.WAVEFORM else (),
            point_count=point_count if point_count > 0 else None,
        )

    def _browse_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Choose logger destination folder",
            self.output_folder.text().strip() or str(Path.cwd()),
        )
        if selected:
            self.output_folder.setText(selected)

    def _refresh_status(self) -> None:
        stats = self._statistics
        self.state_label.setText(self._state.value)
        elapsed = 0.0
        if stats.started_monotonic is not None:
            elapsed = max(0.0, time.monotonic() - stats.started_monotonic)
        rate = stats.records_written / elapsed if elapsed > 0 else 0.0
        self.statistics_label.setText(
            f"captured {stats.records_captured} · written {stats.records_written} · "
            f"skipped {stats.skipped} · failed {stats.failed} · {rate:.3f} records/s"
        )
        self.last_file_label.setText(str(self.last_file) if self.last_file else "No file yet")
        self.error_label.setText(stats.last_error)

    def _update_controls(self) -> None:
        active = self._state in {LoggerState.RUNNING, LoggerState.PAUSED}
        editable = self._connected and not self._closed and not active and not self._busy
        self.start_button.setEnabled(editable and self._session is None)
        self.pause_button.setEnabled(active)
        self.pause_button.setText("Resume" if self._state is LoggerState.PAUSED else "Pause")
        self.stop_button.setEnabled(active)
        for widget in (
            self.mode_combo,
            self.interval,
            self.point_count,
            self.output_folder,
            self.browse_button,
            self.output_format,
            *self.channel_checks.values(),
            *self.slot_checks.values(),
        ):
            widget.setEnabled(editable)
        mode = self.mode_combo.currentData()
        if isinstance(mode, LoggerMode):
            for check in self.channel_checks.values():
                check.setEnabled(editable and mode is not LoggerMode.MEASUREMENTS)
            for check in self.slot_checks.values():
                check.setEnabled(editable and mode is not LoggerMode.WAVEFORM)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["LoggerPage"]
