"""Periodic-image and waveform-record automation page for the DPO4Desk shell."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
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
from ...config import FileNaming, build_output_path, resolve_output_folder
from ...preferences import GuiPreferences
from ...workflows.automation import (
    AutomationState,
    PeriodicImageConfig,
    PeriodicImageController,
    RunLimits,
    RunLimitTracker,
    collision_safe_path,
    save_full_record_csv,
)
from ...workflows.recipe_target import BackendRecipeTarget
from ..workers import BackendTaskRunner

_INTERVAL_FACTORS = {"seconds": 1.0, "minutes": 60.0, "hours": 3600.0}


class AutomationPage(QWidget):
    """A1 periodic scope-image capture and A3 waveform-record logging."""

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
        self._controller = PeriodicImageController()
        self._limit_tracker: RunLimitTracker | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(False)
        self._timer.timeout.connect(self._on_timer)
        self._closed = False
        self._connected = bool(backend.connected)
        self._waveform_busy = False
        self.last_path: Path | None = None
        self.last_csv: Path | None = None
        self._build_ui()
        self._update_controls()
        self._refresh_status()

    @property
    def controller(self) -> PeriodicImageController:
        return self._controller

    @property
    def last_capture_path(self) -> Path | None:
        return self.last_path

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        status_group = QGroupBox("Status")
        status_form = QFormLayout(status_group)
        self.state_label = QLabel("Idle")
        self.state_label.setObjectName("automationState")
        self.statistics_label = QLabel("")
        self.statistics_label.setWordWrap(True)
        self.last_path_label = QLabel("No capture yet")
        self.last_path_label.setWordWrap(True)
        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        status_form.addRow("State", self.state_label)
        status_form.addRow("Statistics", self.statistics_label)
        status_form.addRow("Last capture", self.last_path_label)
        status_form.addRow("Last error", self.error_label)
        layout.addWidget(status_group)

        setup_group = QGroupBox("Periodic image capture")
        setup_form = QFormLayout(setup_group)
        interval_row = QHBoxLayout()
        self.interval_value = QDoubleSpinBox()
        self.interval_value.setRange(1.0, 604800.0)
        self.interval_value.setDecimals(1)
        self.interval_value.setValue(10.0)
        interval_row.addWidget(self.interval_value)
        self.interval_unit = QComboBox()
        self.interval_unit.addItems(["seconds", "minutes", "hours"])
        interval_row.addWidget(self.interval_unit)
        setup_form.addRow("Interval", interval_row)

        folder_row = QHBoxLayout()
        initial_folder = self._preferences.output_folder if self._preferences is not None else ""
        self.output_folder = QLineEdit(initial_folder)
        self.output_folder.setPlaceholderText("scope_gui_output")
        folder_row.addWidget(self.output_folder, 1)
        self.browse_button = QPushButton("Browse…")
        self.browse_button.clicked.connect(self._browse_folder)
        folder_row.addWidget(self.browse_button)
        setup_form.addRow("Output folder", folder_row)

        self.prefix = QLineEdit("auto")
        self.prefix.setPlaceholderText("auto")
        setup_form.addRow("Filename prefix", self.prefix)
        layout.addWidget(setup_group)

        limits_group = QGroupBox("Run limits")
        limits_form = QFormLayout(limits_group)
        self.max_events = QSpinBox()
        self.max_events.setRange(0, 1_000_000_000)
        self.max_events.setSpecialValueText("Unlimited")
        self.max_events.setValue(0)
        limits_form.addRow("Maximum captures", self.max_events)
        self.max_duration = QDoubleSpinBox()
        self.max_duration.setRange(0.0, 86_400.0)
        self.max_duration.setDecimals(1)
        self.max_duration.setSuffix(" s")
        self.max_duration.setSpecialValueText("Unlimited")
        self.max_duration.setValue(0.0)
        limits_form.addRow("Maximum duration", self.max_duration)
        layout.addWidget(limits_group)

        waveform_group = QGroupBox("Waveform record")
        waveform_layout = QVBoxLayout(waveform_group)
        self.waveform_button = QPushButton("Save full record CSV")
        self.waveform_button.clicked.connect(self.save_waveform_record)
        waveform_layout.addWidget(self.waveform_button)
        self.waveform_label = QLabel("No waveform record yet")
        self.waveform_label.setWordWrap(True)
        waveform_layout.addWidget(self.waveform_label)
        layout.addWidget(waveform_group)

        controls = QHBoxLayout()
        self.run_once_button = QPushButton("Run once")
        self.run_once_button.clicked.connect(self.run_once)
        controls.addWidget(self.run_once_button)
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

        self.status_label = QLabel("Ready")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def save_waveform_record(self) -> None:
        if (
            self._closed
            or not self._connected
            or self._waveform_busy
            or self._controller.state is not AutomationState.IDLE
        ):
            return
        naming = FileNaming(
            prefix=self.prefix.text().strip(),
            base="waveform",
            extension=".csv",
            fallback="waveform",
        )
        target = collision_safe_path(
            build_output_path(
                resolve_output_folder(
                    self.output_folder.text().strip(), default_name="scope_gui_output"
                ),
                naming,
            )
        )
        self._waveform_busy = True
        self._set_status(f"Saving waveform record {target.name}…")
        self._update_controls()
        target_scope = BackendRecipeTarget(self.backend)

        def operation():
            return save_full_record_csv(target_scope, target)

        def success(result: object) -> None:
            self._waveform_busy = False
            if self._closed:
                return
            error = getattr(result, "error", "")
            if error:
                self._set_status(f"Waveform record failed: {error}", error=True)
            else:
                csv_path = getattr(result, "csv_path", None)
                self.last_csv = Path(str(csv_path)) if csv_path is not None else target
                self.waveform_label.setText(str(self.last_csv))
                self._set_status(f"Saved waveform record {self.last_csv}")
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._waveform_busy = False
            if not self._closed:
                self._set_status(f"Waveform record failed: {error}", error=True)
                self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._waveform_busy = False
            self._set_status(f"Waveform record failed: {exc}", error=True)
            self._update_controls()

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self._controller.state is not AutomationState.IDLE:
            self.stop()
            self._set_status("Disconnected; automation stopped", error=True)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._timer.stop()
        self._controller.stop()

    def run_once(self) -> None:
        if self._closed or not self._connected:
            return
        self._begin_event(force=True)

    def start(self) -> None:
        if self._closed or not self._connected:
            return
        if self._controller.state is not AutomationState.IDLE:
            return
        try:
            seconds = self._interval_seconds()
            self._controller.start(PeriodicImageConfig(seconds))
            limits = self._run_limits()
            self._limit_tracker = RunLimitTracker(limits) if limits.enabled else None
            if self._limit_tracker is not None:
                self._limit_tracker.start(time.monotonic())
        except ValueError as exc:
            self._set_status(f"Automation could not start: {exc}", error=True)
            return
        self._timer.start(max(1, int(seconds * 1000)))
        self._set_status("Periodic automation started")
        self._refresh_status()
        self._update_controls()

    def toggle_pause(self) -> None:
        if self._controller.state is AutomationState.RUNNING:
            self._controller.pause()
            self._timer.stop()
            self._set_status("Automation paused")
        elif self._controller.state is AutomationState.PAUSED:
            self._controller.resume()
            self._timer.start(max(1, int(self._interval_seconds() * 1000)))
            self._set_status("Automation resumed")
        else:
            return
        self._refresh_status()
        self._update_controls()

    def stop(self) -> None:
        self._timer.stop()
        self._controller.stop()
        if self._limit_tracker is not None:
            self._limit_tracker.reset()
        self._set_status("Automation stopped")
        self._refresh_status()
        self._update_controls()

    def _on_timer(self) -> None:
        self._begin_event(force=False)

    def _begin_event(self, *, force: bool) -> None:
        token = self._controller.begin_event(force=force)
        if token is None:
            self._refresh_status()
            return
        naming = FileNaming(
            prefix=self.prefix.text().strip(),
            base="automation",
            extension=".png",
            fallback="automation",
        )
        target = collision_safe_path(
            build_output_path(
                resolve_output_folder(
                    self.output_folder.text().strip(), default_name="scope_gui_output"
                ),
                naming,
            )
        )
        self._set_status(f"Capturing {target.name}…")
        operation = lambda: self.backend.save_screen_png(target)
        self._submit(operation, token)

    def _submit(self, operation, token) -> None:
        def success(result: object) -> None:
            if self._closed:
                return
            finished = self._controller.finish_event(token, success=True)
            if not finished:
                return
            self.last_path = Path(str(result))
            self._set_status(f"Captured {self.last_path}")
            self._apply_run_limits()
            self._refresh_status()

        def failure(error: BaseException) -> None:
            if self._closed:
                return
            finished = self._controller.finish_event(token, success=False, error=str(error))
            if not finished:
                return
            self._set_status(f"Capture failed: {error}", error=True)
            self._apply_run_limits()
            self._refresh_status()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._controller.finish_event(token, success=False, error=str(exc))
            self._set_status(f"Capture failed: {exc}", error=True)
            self._refresh_status()

    def _apply_run_limits(self) -> None:
        if self._limit_tracker is None or self._controller.state is AutomationState.IDLE:
            return
        status = self._limit_tracker.status(
            self._controller.statistics.succeeded,
            time.monotonic(),
        )
        if status.reached:
            self._timer.stop()
            self._controller.stop()
            self._set_status(f"Automation stopped: {status.reason}")
            self._update_controls()

    def _interval_seconds(self) -> float:
        factor = _INTERVAL_FACTORS[self.interval_unit.currentText()]
        return float(self.interval_value.value()) * factor

    def _run_limits(self) -> RunLimits:
        events = int(self.max_events.value())
        duration = float(self.max_duration.value())
        return RunLimits(
            max_events=events if events > 0 else None,
            max_duration_s=duration if duration > 0 else None,
        )

    def _browse_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Choose automation output folder",
            self.output_folder.text().strip() or str(Path.cwd()),
        )
        if selected:
            self.output_folder.setText(selected)

    def _refresh_status(self) -> None:
        stats = self._controller.statistics
        self.state_label.setText(self._controller.state.value)
        self.statistics_label.setText(
            f"attempted {stats.attempted} · succeeded {stats.succeeded} · "
            f"skipped {stats.skipped} · failed {stats.failed}"
        )
        if self.last_path is not None:
            self.last_path_label.setText(str(self.last_path))
        self.error_label.setText(stats.last_error)

    def _update_controls(self) -> None:
        editable = (
            self._connected
            and not self._closed
            and not self._waveform_busy
            and self._controller.state is AutomationState.IDLE
        )
        for widget in (
            self.interval_value,
            self.interval_unit,
            self.output_folder,
            self.browse_button,
            self.prefix,
            self.max_events,
            self.max_duration,
        ):
            widget.setEnabled(editable)
        self.start_button.setEnabled(editable)
        self.waveform_button.setEnabled(editable)
        self.run_once_button.setEnabled(
            self._connected and not self._closed and not self._waveform_busy
        )
        self.pause_button.setEnabled(
            self._controller.state in {AutomationState.RUNNING, AutomationState.PAUSED}
        )
        self.pause_button.setText(
            "Resume" if self._controller.state is AutomationState.PAUSED else "Pause"
        )
        self.stop_button.setEnabled(self._controller.state is not AutomationState.IDLE)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["AutomationPage"]
