"""Acquisition page for the DPO4Desk composition shell."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...backend import AcquisitionConfiguration, ScopeBackend, WaveformTrace
from ..widgets import WaveformPlot
from ..workers import BackendTaskRunner

ACQUISITION_MODES = ("SAMPLE", "PEAKDETECT", "HIRES", "AVERAGE", "ENVELOPE")
AVERAGE_COUNTS = ("2", "4", "8", "16", "32", "64", "128", "256", "512")
RECORD_LENGTH_LABELS = ("1k", "10k", "100k", "1M", "10M")
RECORD_LENGTH_POINTS_BY_LABEL = {
    "1K": 1_000,
    "10K": 10_000,
    "100K": 100_000,
    "1M": 1_000_000,
    "10M": 10_000_000,
}
RECORD_LENGTH_LABEL_BY_POINTS = dict(
    zip(RECORD_LENGTH_POINTS_BY_LABEL.values(), RECORD_LENGTH_LABELS)
)


def _display_points(
    trace: WaveformTrace,
    *,
    max_points: int = 2000,
) -> tuple[tuple[float, float], ...]:
    """Return bounded display points; called on the backend worker thread."""
    count = trace.sample_count
    if count == 0:
        return ()
    step = max(1, count // max_points)
    indices = list(range(0, count, step))
    if indices[-1] != count - 1:
        indices.append(count - 1)
    return tuple((trace.time_at(index), trace.voltage_at(index)) for index in indices)


class AcquisitionPage(QWidget):
    """Read waveforms and control acquisition through the backend contract."""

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
        self._busy = False
        self._closed = False
        self._connected = bool(backend.connected)
        self.last_trace: WaveformTrace | None = None
        self._build_ui()
        self._state_timer = QTimer(self)
        self._state_timer.setSingleShot(True)
        self._state_timer.timeout.connect(self.refresh_state)
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        controls = QGroupBox("Acquisition control")
        controls_layout = QVBoxLayout(controls)
        buttons = QHBoxLayout()
        self.run_button = QPushButton("Run")
        self.run_button.clicked.connect(self._run)
        buttons.addWidget(self.run_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self._stop)
        buttons.addWidget(self.stop_button)
        self.single_button = QPushButton("Single")
        self.single_button.clicked.connect(self._single)
        buttons.addWidget(self.single_button)
        self.continuous_button = QPushButton("Continuous")
        self.continuous_button.clicked.connect(self._continuous)
        buttons.addWidget(self.continuous_button)
        self.force_button = QPushButton("Force trigger")
        self.force_button.clicked.connect(self._force_trigger)
        buttons.addWidget(self.force_button)
        self.refresh_state_button = QPushButton("Refresh state")
        self.refresh_state_button.clicked.connect(self.refresh_state)
        buttons.addWidget(self.refresh_state_button)
        buttons.addStretch(1)
        controls_layout.addLayout(buttons)
        self.state_label = QLabel("Disconnected")
        self.state_label.setObjectName("acquisitionState")
        controls_layout.addWidget(self.state_label)
        layout.addWidget(controls)

        setup_group = QGroupBox("Acquisition setup")
        setup_form = QFormLayout(setup_group)
        self.acquisition_mode = QComboBox()
        self.acquisition_mode.setEditable(True)
        self.acquisition_mode.addItems(ACQUISITION_MODES)
        self.acquisition_mode.setCurrentText("SAMPLE")
        setup_form.addRow("Mode", self.acquisition_mode)
        self.average_count = QComboBox()
        self.average_count.setEditable(True)
        self.average_count.addItems(AVERAGE_COUNTS)
        self.average_count.setCurrentText("16")
        setup_form.addRow("Average count", self.average_count)
        self.record_length = QComboBox()
        self.record_length.setEditable(True)
        self.record_length.addItems(RECORD_LENGTH_LABELS)
        self.record_length.setCurrentText("1k")
        setup_form.addRow("Record length", self.record_length)
        setup_buttons = QHBoxLayout()
        self.read_setup_button = QPushButton("Read acquisition setup")
        self.read_setup_button.clicked.connect(self._read_setup)
        setup_buttons.addWidget(self.read_setup_button)
        self.apply_setup_button = QPushButton("Apply acquisition setup")
        self.apply_setup_button.clicked.connect(self._apply_setup)
        setup_buttons.addWidget(self.apply_setup_button)
        setup_buttons.addStretch(1)
        setup_form.addRow(setup_buttons)
        self.acquisition_mode.currentTextChanged.connect(self._update_average_count_enabled)
        layout.addWidget(setup_group)

        waveform_group = QGroupBox("Waveform")
        waveform_layout = QVBoxLayout(waveform_group)
        form = QFormLayout()
        self.channel = QSpinBox()
        self.channel.setRange(1, 4)
        self.channel.setValue(1)
        form.addRow("Channel", self.channel)
        self.points = QSpinBox()
        self.points.setRange(100, 2_000_000)
        self.points.setValue(1000)
        self.points.setSingleStep(1000)
        form.addRow("Points", self.points)
        self.read_button = QPushButton("Read waveform")
        self.read_button.clicked.connect(self._read_waveform)
        form.addRow(self.read_button)
        waveform_layout.addLayout(form)
        self.metadata_label = QLabel("No waveform loaded")
        self.metadata_label.setWordWrap(True)
        waveform_layout.addWidget(self.metadata_label)
        self.plot = WaveformPlot()
        waveform_layout.addWidget(self.plot, 1)
        layout.addWidget(waveform_group, 1)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("acquisitionStatus")
        layout.addWidget(self.status_label)

    def set_connected(self, connected: bool) -> None:
        """Enable controls only while the shared backend is connected."""
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self._state_timer.stop()
            self.last_trace = None
            self.plot.clear_waveform()
            self.metadata_label.setText("No waveform loaded")
            self.state_label.setText("Disconnected")
        elif not was_connected and not self._busy:
            self._state_timer.start(0)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._state_timer.stop()

    def refresh_state(self) -> None:
        self._submit(
            self.backend.acquisition_running,
            self._state_updated,
            "Reading acquisition state…",
        )

    def _run(self) -> None:
        self._submit(
            self._run_operation,
            self._state_updated,
            "Starting acquisition…",
        )

    def _run_operation(self) -> bool:
        self.backend.run_acquisition()
        return self.backend.acquisition_running()

    def _stop(self) -> None:
        self._submit(
            self._stop_operation,
            self._state_updated,
            "Stopping acquisition…",
        )

    def _stop_operation(self) -> bool:
        self.backend.stop_acquisition()
        return self.backend.acquisition_running()

    def _single(self) -> None:
        self._submit(
            self._single_operation,
            self._state_updated,
            "Starting single acquisition…",
        )

    def _single_operation(self) -> bool:
        self.backend.single_acquisition()
        return self.backend.acquisition_running()

    def _continuous(self) -> None:
        self._submit(
            self._continuous_operation,
            self._state_updated,
            "Starting continuous acquisition…",
        )

    def _continuous_operation(self) -> bool:
        self.backend.continuous_acquisition()
        return self.backend.acquisition_running()

    def _force_trigger(self) -> None:
        self._submit(
            self._force_operation,
            self._state_updated,
            "Forcing trigger…",
        )

    def _force_operation(self) -> bool:
        self.backend.force_trigger()
        return self.backend.acquisition_running()

    def _read_setup(self) -> None:
        self._submit(
            self.backend.get_acquisition_setup,
            self._setup_loaded,
            "Reading acquisition setup…",
        )

    def _apply_setup(self) -> None:
        mode = self.acquisition_mode.currentText().strip().upper() or None
        try:
            average_count = (
                _parse_average_count(self.average_count.currentText())
                if mode == "AVERAGE"
                else None
            )
            record_length = _parse_record_length(self.record_length.currentText())
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        configuration = AcquisitionConfiguration(
            mode=mode,
            average_count=average_count,
            record_length=record_length,
        )

        def operation() -> AcquisitionConfiguration:
            self.backend.configure_acquisition(configuration)
            return self.backend.get_acquisition_setup()

        self._submit(operation, self._setup_loaded, "Applying acquisition setup…")

    def _setup_loaded(self, result: object) -> None:
        configuration: AcquisitionConfiguration = result  # type: ignore[assignment]
        if configuration.mode:
            _set_combo_text(self.acquisition_mode, configuration.mode)
        if configuration.average_count is not None:
            _set_combo_text(self.average_count, str(configuration.average_count))
        if configuration.record_length is not None:
            _set_combo_text(
                self.record_length,
                _record_length_label(configuration.record_length),
            )
        self._update_average_count_enabled()
        self._set_status("Loaded acquisition setup")

    def _update_average_count_enabled(self) -> None:
        enabled = (
            self._connected
            and not self._busy
            and not self._closed
            and self.acquisition_mode.currentText().strip().upper() == "AVERAGE"
        )
        self.average_count.setEnabled(enabled)

    def _read_waveform(self) -> None:
        channel = self.channel.value()
        points = self.points.value()

        def operation() -> tuple[WaveformTrace, tuple[tuple[float, float], ...]]:
            trace = self.backend.read_waveform(channel, points=points)
            return trace, _display_points(trace)

        self._submit(operation, self._waveform_loaded, f"Reading CH{channel} waveform…")

    def _waveform_loaded(self, result: object) -> None:
        trace, display_points = result  # type: ignore[misc]
        self.last_trace = trace
        self.plot.set_waveform(
            display_points,
            x_unit=trace.preamble.x_unit,
            y_unit=trace.preamble.y_unit,
        )
        self.metadata_label.setText(
            f"{trace.display_name} · {trace.sample_count} samples · "
            f"showing {len(display_points)} points · "
            f"{trace.preamble.x_increment:g} {trace.preamble.x_unit}/sample"
        )
        self._set_status(f"Loaded {trace.display_name}")

    def _state_updated(self, result: object) -> None:
        running = bool(result)
        self.state_label.setText("Running" if running else "Stopped")
        self._set_status("Acquisition running" if running else "Acquisition stopped")

    def _submit(self, operation, on_success, busy_message: str) -> None:
        if self._closed or self._busy or not self._connected:
            return
        self._set_busy(True)
        self._set_status(busy_message)

        def success(result: object) -> None:
            self._set_busy(False)
            if not self._closed:
                on_success(result)
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._set_busy(False)
            if not self._closed:
                self._set_status(str(error), error=True)
            self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._set_busy(False)
            self._set_status(str(exc), error=True)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_controls()

    def _update_controls(self) -> None:
        enabled = self._connected and not self._busy and not self._closed
        for button in (
            self.run_button,
            self.stop_button,
            self.single_button,
            self.continuous_button,
            self.force_button,
            self.refresh_state_button,
            self.read_button,
            self.read_setup_button,
            self.apply_setup_button,
        ):
            button.setEnabled(enabled)
        self.channel.setEnabled(enabled)
        self.points.setEnabled(enabled)
        self.acquisition_mode.setEnabled(enabled)
        self.record_length.setEnabled(enabled)
        self._update_average_count_enabled()
        if not self._connected:
            self.state_label.setText("Disconnected")

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


def _parse_average_count(text: str) -> int | None:
    value = text.strip()
    if not value:
        return None
    try:
        count = int(value)
    except ValueError as exc:
        raise ValueError("Average count must be one of the supported counts.") from exc
    if count not in {int(item) for item in AVERAGE_COUNTS}:
        raise ValueError("Average count must be one of the supported counts.")
    return count


def _parse_record_length(text: str) -> int | None:
    value = text.strip()
    if not value:
        return None
    upper = value.upper()
    if upper in RECORD_LENGTH_POINTS_BY_LABEL:
        return RECORD_LENGTH_POINTS_BY_LABEL[upper]
    try:
        points = int(float(value))
    except ValueError as exc:
        raise ValueError("Record length must be a positive point count or label.") from exc
    if points <= 0:
        raise ValueError("Record length must be a positive point count or label.")
    return points


def _record_length_label(points: int) -> str:
    return RECORD_LENGTH_LABEL_BY_POINTS.get(points, str(points))


def _set_combo_text(combo: QComboBox, text: str) -> None:
    combo.setCurrentText(text)


__all__ = ["AcquisitionPage"]
