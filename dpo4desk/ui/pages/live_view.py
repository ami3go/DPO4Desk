"""Live waveform view page for the DPO4Desk shell."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend
from ...workflows.live_stream import (
    LiveStreamEngine,
    StreamConfig,
    StreamState,
    capture_group,
)
from ..widgets import LiveWaveformPlot
from ..workers import BackendTaskRunner


class LiveViewPage(QWidget):
    """Stream selected channels through the A22 engine and backend worker."""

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
        self.engine = LiveStreamEngine()
        self._closed = False
        self._connected = bool(backend.connected)
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._on_timer)
        self._build_ui()
        self._refresh_status()
        self._update_controls()

    @property
    def state(self) -> StreamState:
        return self.engine.state

    @property
    def last_error(self) -> str | None:
        return self.engine.last_error

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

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

        settings_group = QGroupBox("Live settings")
        settings_form = QFormLayout(settings_group)
        sources_row = QHBoxLayout()
        self.source_checks: dict[str, QCheckBox] = {}
        for index in range(1, 5):
            source = f"CH{index}"
            check = QCheckBox(source)
            check.setChecked(index == 1)
            self.source_checks[source] = check
            sources_row.addWidget(check)
        settings_form.addRow("Sources", sources_row)
        self.target_hz = QDoubleSpinBox()
        self.target_hz.setRange(0.1, 20.0)
        self.target_hz.setDecimals(2)
        self.target_hz.setValue(2.0)
        self.target_hz.setSuffix(" Hz")
        settings_form.addRow("Update rate", self.target_hz)
        self.point_count = QSpinBox()
        self.point_count.setRange(0, 1_000_000)
        self.point_count.setSpecialValueText("Full scope record")
        self.point_count.setValue(0)
        settings_form.addRow("Point count", self.point_count)
        self.render_points = QSpinBox()
        self.render_points.setRange(100, 50_000)
        self.render_points.setSingleStep(500)
        self.render_points.setValue(2_000)
        settings_form.addRow("Render points", self.render_points)
        layout.addWidget(settings_group)

        status_group = QGroupBox("Status")
        status_form = QFormLayout(status_group)
        self.state_label = QLabel("IDLE")
        self.state_label.setObjectName("liveViewState")
        self.stats_label = QLabel("")
        self.stats_label.setWordWrap(True)
        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        status_form.addRow("State", self.state_label)
        status_form.addRow("Statistics", self.stats_label)
        status_form.addRow("Last error", self.error_label)
        layout.addWidget(status_group)

        self.status_label = QLabel("Ready")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.plot = LiveWaveformPlot()
        layout.addWidget(self.plot, 1)

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self.engine.state not in {
            StreamState.IDLE,
            StreamState.ERROR,
        }:
            self.stop()
            self._set_status("Disconnected; live view stopped", error=True)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        self._timer.stop()
        self.engine.stop()

    def start(self) -> None:
        if self._closed or not self._connected:
            return
        if self.engine.state not in {StreamState.IDLE, StreamState.ERROR}:
            return
        sources = tuple(source for source, check in self.source_checks.items() if check.isChecked())
        if not sources:
            self._set_status("Select at least one live source", error=True)
            return
        points = int(self.point_count.value())
        try:
            config = StreamConfig(
                sources=sources,
                point_count=points if points > 0 else None,
                target_hz=float(self.target_hz.value()),
                render_points=int(self.render_points.value()),
            )
            self.engine.start(config)
        except ValueError as exc:
            self._set_status(f"Live view could not start: {exc}", error=True)
            return
        self._timer.start()
        self._set_status("Live view started")
        self._refresh_status()
        self._update_controls()

    def toggle_pause(self) -> None:
        if self.engine.state in {StreamState.RUNNING, StreamState.STARTING}:
            self.engine.pause()
            self._timer.stop()
            self._set_status("Live view paused")
        elif self.engine.state is StreamState.PAUSED:
            self.engine.resume()
            self._timer.start()
            self._set_status("Live view resumed")
        else:
            return
        self._refresh_status()
        self._update_controls()

    def stop(self) -> None:
        self._timer.stop()
        self.engine.stop()
        self._set_status("Live view stopped")
        self._refresh_status()
        self._update_controls()

    def _on_timer(self) -> None:
        if self._closed:
            return
        token = self.engine.begin_due()
        if token is None:
            return
        config = self.engine.config
        generation, sequence = token
        operation = lambda: capture_group(self.backend, config, generation, sequence)
        self._submit(operation, token, sequence)

    def _submit(self, operation, token, sequence: int) -> None:
        def success(result: object) -> None:
            if self._closed:
                return
            if not self.engine.complete(token, result):  # type: ignore[arg-type]
                self._refresh_status()
                return
            group = self.engine.take_latest()
            if group is not None:
                self._show_group(group)
            self._refresh_status()
            self._set_status(f"Live frame {sequence} rendered")
            if self.engine.state is StreamState.ERROR:
                self._timer.stop()
                self._set_status(f"Live view failed: {self.engine.last_error}", error=True)
            self._update_controls()

        def failure(error: BaseException) -> None:
            if self._closed:
                return
            self.engine.fail(token, error)
            self._timer.stop()
            self._set_status(f"Live view failed: {error}", error=True)
            self._refresh_status()
            self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self.engine.fail(token, exc)
            self._timer.stop()
            self._set_status(f"Live view failed: {exc}", error=True)
            self._refresh_status()
            self._update_controls()

    def _show_group(self, group) -> None:
        frames = group.frames
        series = [(frame.waveform.source, frame.render_x, frame.render_y) for frame in frames]
        if frames:
            preamble = frames[0].waveform.preamble
            x_unit = preamble.x_unit
            y_unit = preamble.y_unit
        else:
            x_unit = "s"
            y_unit = "V"
        self.plot.set_series(series, x_unit=x_unit or "s", y_unit=y_unit or "V")

    def _refresh_status(self) -> None:
        stats = self.engine.stats()
        self.state_label.setText(self.engine.state.value)
        self.stats_label.setText(
            f"acquired {stats.frames_acquired} · rendered {stats.frames_rendered} · "
            f"replaced {stats.frames_replaced} · skipped {stats.deadlines_skipped} · "
            f"{stats.acquisition_fps:.2f} frames/s · last {stats.latest_acquisition_s:.3f} s"
        )
        self.error_label.setText(self.engine.last_error or "")

    def _update_controls(self) -> None:
        active = self.engine.state in {
            StreamState.STARTING,
            StreamState.RUNNING,
            StreamState.PAUSED,
        }
        editable = self._connected and not self._closed and not active
        self.start_button.setEnabled(editable)
        self.pause_button.setEnabled(active)
        self.pause_button.setText("Resume" if self.engine.state is StreamState.PAUSED else "Pause")
        self.stop_button.setEnabled(active)
        for widget in (
            *self.source_checks.values(),
            self.target_hz,
            self.point_count,
            self.render_points,
        ):
            widget.setEnabled(editable)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label = getattr(self, "status_label", None)
        if self.status_label is not None:
            self.status_label.setText(message)
            self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["LiveViewPage"]
