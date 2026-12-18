"""Periodic-image, waveform-record, conditional and burst automation page."""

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
from ...config import FileNaming, build_output_path, resolve_output_folder
from ...preferences import GuiPreferences
from ...workflows.automation import (
    CONDITION_OPERATORS,
    ArtifactAction,
    AutomationState,
    BurstConfig,
    ConditionalCaptureConfig,
    ConditionalEvaluator,
    PeriodicImageConfig,
    PeriodicImageController,
    RunLimits,
    RunLimitTracker,
    collision_safe_path,
    run_burst_event,
    run_conditional_poll,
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
        self._conditional_busy = False
        self._conditional_evaluator: ConditionalEvaluator | None = None
        self._burst_busy = False
        self._burst_cancel_event: threading.Event | None = None
        self.last_path: Path | None = None
        self.last_csv: Path | None = None
        self.last_conditional: object | None = None
        self.last_burst: list[object] | None = None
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

        conditional_group = QGroupBox("Conditional capture")
        conditional_form = QFormLayout(conditional_group)
        self.conditional_slot = QSpinBox()
        self.conditional_slot.setRange(1, 8)
        self.conditional_slot.setValue(1)
        conditional_form.addRow("Measurement slot", self.conditional_slot)
        self.conditional_operator = QComboBox()
        self.conditional_operator.addItems(CONDITION_OPERATORS)
        conditional_form.addRow("Operator", self.conditional_operator)
        self.conditional_threshold = QDoubleSpinBox()
        self.conditional_threshold.setRange(-1.0e9, 1.0e9)
        self.conditional_threshold.setDecimals(6)
        self.conditional_threshold.setValue(0.0)
        conditional_form.addRow("Threshold", self.conditional_threshold)
        self.conditional_high = QDoubleSpinBox()
        self.conditional_high.setRange(-1.0e9, 1.0e9)
        self.conditional_high.setDecimals(6)
        self.conditional_high.setValue(0.0)
        conditional_form.addRow("High limit", self.conditional_high)
        self.conditional_matches = QSpinBox()
        self.conditional_matches.setRange(1, 100)
        self.conditional_matches.setValue(1)
        conditional_form.addRow("Consecutive matches", self.conditional_matches)
        self.conditional_cooldown = QDoubleSpinBox()
        self.conditional_cooldown.setRange(1.0, 86_400.0)
        self.conditional_cooldown.setDecimals(1)
        self.conditional_cooldown.setValue(1.0)
        self.conditional_cooldown.setSuffix(" s")
        conditional_form.addRow("Cooldown", self.conditional_cooldown)
        self.conditional_action = QComboBox()
        self.conditional_action.addItem("Image", ArtifactAction.IMAGE)
        self.conditional_action.addItem("CSV", ArtifactAction.CSV)
        self.conditional_action.addItem("Image + CSV", ArtifactAction.IMAGE_CSV)
        conditional_form.addRow("Capture action", self.conditional_action)
        conditional_buttons = QHBoxLayout()
        self.poll_condition_button = QPushButton("Poll condition")
        self.poll_condition_button.clicked.connect(self.poll_condition)
        conditional_buttons.addWidget(self.poll_condition_button)
        self.reset_condition_button = QPushButton("Reset condition")
        self.reset_condition_button.clicked.connect(self.reset_condition)
        conditional_buttons.addWidget(self.reset_condition_button)
        conditional_form.addRow(conditional_buttons)
        self.conditional_label = QLabel("No conditional poll yet")
        self.conditional_label.setWordWrap(True)
        conditional_form.addRow(self.conditional_label)
        layout.addWidget(conditional_group)

        burst_group = QGroupBox("Burst capture")
        burst_form = QFormLayout(burst_group)
        self.burst_count = QSpinBox()
        self.burst_count.setRange(1, 1_000_000)
        self.burst_count.setValue(2)
        burst_form.addRow("Event count", self.burst_count)
        self.burst_delay = QDoubleSpinBox()
        self.burst_delay.setRange(0.0, 604800.0)
        self.burst_delay.setDecimals(1)
        self.burst_delay.setSuffix(" s")
        self.burst_delay.setValue(0.0)
        burst_form.addRow("Delay between events", self.burst_delay)
        self.burst_action = QComboBox()
        self.burst_action.addItem("Image", ArtifactAction.IMAGE)
        self.burst_action.addItem("CSV", ArtifactAction.CSV)
        self.burst_action.addItem("Image + CSV", ArtifactAction.IMAGE_CSV)
        burst_form.addRow("Capture action", self.burst_action)
        self.burst_single = QCheckBox("Wait for a fresh Single acquisition")
        burst_form.addRow(self.burst_single)
        burst_buttons = QHBoxLayout()
        self.run_burst_button = QPushButton("Run burst")
        self.run_burst_button.clicked.connect(self.run_burst)
        burst_buttons.addWidget(self.run_burst_button)
        self.cancel_burst_button = QPushButton("Cancel burst")
        self.cancel_burst_button.clicked.connect(self.cancel_burst)
        burst_buttons.addWidget(self.cancel_burst_button)
        burst_form.addRow(burst_buttons)
        self.burst_label = QLabel("No burst yet")
        self.burst_label.setWordWrap(True)
        burst_form.addRow(self.burst_label)
        layout.addWidget(burst_group)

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
            or self._conditional_busy
            or self._burst_busy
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

    def run_burst(self) -> None:
        if (
            self._closed
            or not self._connected
            or self._burst_busy
            or self._waveform_busy
            or self._conditional_busy
            or self._controller.state is not AutomationState.IDLE
        ):
            return
        action = self.burst_action.currentData()
        if not isinstance(action, ArtifactAction):
            action = ArtifactAction(str(action))
        try:
            config = BurstConfig(
                count=int(self.burst_count.value()),
                delay_s=float(self.burst_delay.value()),
                action=action,
                single_acquisition=self.burst_single.isChecked(),
            )
        except ValueError as exc:
            self._set_status(f"Burst configuration is invalid: {exc}", error=True)
            return
        folder = resolve_output_folder(
            self.output_folder.text().strip(), default_name="scope_gui_output"
        )
        prefix = self.prefix.text().strip()
        cancel_event = threading.Event()
        self._burst_cancel_event = cancel_event
        self._burst_busy = True
        self.last_burst = None
        self._set_status(f"Running burst of {config.count} event(s)…")
        self._update_controls()
        target_scope = BackendRecipeTarget(self.backend)

        def operation():
            results: list[object] = []
            for index in range(1, config.count + 1):
                if index > 1 and config.delay_s > 0 and cancel_event.wait(config.delay_s):
                    break
                if cancel_event.is_set():
                    break
                image_path = collision_safe_path(
                    build_output_path(
                        folder,
                        FileNaming(
                            prefix=prefix,
                            base=f"burst_{index:04d}",
                            extension=".png",
                            fallback="burst",
                        ),
                    )
                )
                csv_path = collision_safe_path(
                    build_output_path(
                        folder,
                        FileNaming(
                            prefix=prefix,
                            base=f"burst_{index:04d}",
                            extension=".csv",
                            fallback="burst",
                        ),
                    )
                )
                image_target = (
                    image_path
                    if action in {ArtifactAction.IMAGE, ArtifactAction.IMAGE_CSV}
                    else None
                )
                csv_target = (
                    csv_path if action in {ArtifactAction.CSV, ArtifactAction.IMAGE_CSV} else None
                )
                result = run_burst_event(
                    target_scope,
                    cancel_event,
                    config,
                    image_path=image_target,
                    csv_path=csv_target,
                )
                results.append(result)
                if result.cancelled or result.timed_out or not result.success:
                    break
            return results

        def success(result: object) -> None:
            self._burst_busy = False
            self._burst_cancel_event = None
            if self._closed:
                return
            results = list(result) if isinstance(result, list) else []
            self.last_burst = results
            captured = sum(1 for item in results if item.success)
            cancelled = any(item.cancelled for item in results)
            timed_out = any(item.timed_out for item in results)
            failed = sum(
                1
                for item in results
                if not item.success and not item.cancelled and not item.timed_out
            )
            if cancelled:
                message = f"Burst cancelled after {captured} captured event(s)"
            elif timed_out:
                message = f"Burst timed out after {captured} captured event(s)"
            elif failed:
                message = f"Burst finished with {captured} captured and {failed} failed event(s)"
            else:
                message = f"Burst completed: {captured} captured event(s)"
            self.burst_label.setText(message)
            self._set_status(message, error=bool(failed or timed_out))
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._burst_busy = False
            self._burst_cancel_event = None
            if not self._closed:
                self._set_status(f"Burst failed: {error}", error=True)
                self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._burst_busy = False
            self._burst_cancel_event = None
            self._set_status(f"Burst failed: {exc}", error=True)
            self._update_controls()

    def cancel_burst(self) -> None:
        if self._burst_cancel_event is not None:
            self._burst_cancel_event.set()
            self.cancel_burst_button.setEnabled(False)
            self._set_status("Cancelling burst…")

    def poll_condition(self) -> None:
        if (
            self._closed
            or not self._connected
            or self._conditional_busy
            or self._waveform_busy
            or self._burst_busy
            or self._controller.state is not AutomationState.IDLE
        ):
            return
        operator = self.conditional_operator.currentText()
        try:
            config = ConditionalCaptureConfig(
                slot=int(self.conditional_slot.value()),
                operator=operator,
                threshold=float(self.conditional_threshold.value()),
                high=(
                    float(self.conditional_high.value())
                    if operator in {"inside", "outside"}
                    else None
                ),
                consecutive_matches=int(self.conditional_matches.value()),
                cooldown_s=float(self.conditional_cooldown.value()),
            )
        except ValueError as exc:
            self._set_status(f"Conditional configuration is invalid: {exc}", error=True)
            return
        if self._conditional_evaluator is None or self._conditional_evaluator.config != config:
            self._conditional_evaluator = ConditionalEvaluator(config)
        evaluator = self._conditional_evaluator
        action = self.conditional_action.currentData()
        if not isinstance(action, ArtifactAction):
            action = ArtifactAction(str(action))
        folder = resolve_output_folder(
            self.output_folder.text().strip(), default_name="scope_gui_output"
        )
        image_path = collision_safe_path(
            build_output_path(
                folder,
                FileNaming(
                    prefix=self.prefix.text().strip(),
                    base="conditional",
                    extension=".png",
                    fallback="conditional",
                ),
            )
        )
        csv_path = collision_safe_path(
            build_output_path(
                folder,
                FileNaming(
                    prefix=self.prefix.text().strip(),
                    base="conditional",
                    extension=".csv",
                    fallback="conditional",
                ),
            )
        )
        image_target = (
            image_path if action in {ArtifactAction.IMAGE, ArtifactAction.IMAGE_CSV} else None
        )
        csv_target = csv_path if action in {ArtifactAction.CSV, ArtifactAction.IMAGE_CSV} else None
        self._conditional_busy = True
        self._set_status("Polling conditional measurement…")
        self._update_controls()
        target_scope = BackendRecipeTarget(self.backend)

        def operation():
            return run_conditional_poll(
                target_scope,
                evaluator,
                now_s=time.monotonic(),
                action=action,
                image_path=image_target,
                csv_path=csv_target,
            )

        def success(result: object) -> None:
            self._conditional_busy = False
            if self._closed:
                return
            self.last_conditional = result
            evaluation = result.evaluation
            artifacts = result.artifacts
            if not evaluation.valid:
                self._set_status(f"Conditional poll invalid: {evaluation.error}", error=True)
                label = f"Invalid: {evaluation.error}"
            elif evaluation.fire and artifacts is not None:
                if artifacts.success:
                    self._set_status("Conditional capture saved")
                    label = f"Fired at {evaluation.value}; captured {artifacts.image_path or artifacts.csv_path}"
                else:
                    self._set_status(f"Conditional capture failed: {artifacts.error}", error=True)
                    label = f"Fired at {evaluation.value}; capture failed: {artifacts.error}"
            else:
                self._set_status(
                    f"Conditional poll: value={evaluation.value}, matched={evaluation.matched}, "
                    f"streak={evaluation.streak}"
                )
                label = (
                    f"value={evaluation.value} matched={evaluation.matched} "
                    f"streak={evaluation.streak} cooldown={evaluation.cooldown_remaining_s:.2f}s"
                )
            self.conditional_label.setText(label)
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._conditional_busy = False
            if not self._closed:
                self._set_status(f"Conditional poll failed: {error}", error=True)
                self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._conditional_busy = False
            self._set_status(f"Conditional poll failed: {exc}", error=True)
            self._update_controls()

    def reset_condition(self) -> None:
        if self._conditional_evaluator is not None:
            self._conditional_evaluator.reset()
        self.last_conditional = None
        self.conditional_label.setText("Condition reset")
        self._set_status("Conditional state reset")

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self._controller.state is not AutomationState.IDLE:
            self.stop()
            self._set_status("Disconnected; automation stopped", error=True)
        if not self._connected and self._burst_cancel_event is not None:
            self._burst_cancel_event.set()
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._timer.stop()
        self._controller.stop()
        if self._burst_cancel_event is not None:
            self._burst_cancel_event.set()

    def run_once(self) -> None:
        if (
            self._closed
            or not self._connected
            or self._waveform_busy
            or self._conditional_busy
            or self._burst_busy
        ):
            return
        self._begin_event(force=True)

    def start(self) -> None:
        if (
            self._closed
            or not self._connected
            or self._waveform_busy
            or self._conditional_busy
            or self._burst_busy
        ):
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
            and not self._conditional_busy
            and not self._burst_busy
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
            self.conditional_slot,
            self.conditional_operator,
            self.conditional_threshold,
            self.conditional_high,
            self.conditional_matches,
            self.conditional_cooldown,
            self.conditional_action,
            self.burst_count,
            self.burst_delay,
            self.burst_action,
            self.burst_single,
        ):
            widget.setEnabled(editable)
        self.start_button.setEnabled(editable)
        self.waveform_button.setEnabled(editable)
        self.poll_condition_button.setEnabled(editable)
        self.reset_condition_button.setEnabled(
            self._connected
            and not self._closed
            and not self._conditional_busy
            and self._conditional_evaluator is not None
        )
        self.run_burst_button.setEnabled(editable)
        self.cancel_burst_button.setEnabled(self._burst_busy)
        self.run_once_button.setEnabled(
            self._connected
            and not self._closed
            and not self._waveform_busy
            and not self._conditional_busy
            and not self._burst_busy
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
