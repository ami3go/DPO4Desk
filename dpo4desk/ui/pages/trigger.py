"""Trigger configuration page for the DPO4Desk shell."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend, TriggerConfiguration
from ..workers import BackendTaskRunner

TRIGGER_MODES = ("AUTO", "NORMAL")
TRIGGER_SOURCES = ("CH1", "CH2", "CH3", "CH4", "AUX", "LINE")
TRIGGER_SLOPES = ("RISE", "FALL", "EITHER")
TRIGGER_COUPLINGS = ("DC", "AC", "HFREJ", "LFREJ", "NOISEREJ")


class TriggerPage(QWidget):
    """Read and edit the supported edge-trigger subset and horizontal position."""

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
        self._build_ui()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        state_group = QGroupBox("Trigger state")
        state_layout = QHBoxLayout(state_group)
        self.state_label = QLabel("Disconnected")
        self.state_label.setObjectName("triggerState")
        state_layout.addWidget(self.state_label)
        state_layout.addStretch(1)
        self.read_state_button = QPushButton("Read state")
        self.read_state_button.clicked.connect(self._read_state)
        state_layout.addWidget(self.read_state_button)
        layout.addWidget(state_group)

        edge_group = QGroupBox("Edge trigger")
        edge_form = QFormLayout(edge_group)
        self.mode = QComboBox()
        self.mode.addItems(TRIGGER_MODES)
        edge_form.addRow("Mode", self.mode)
        self.source = QComboBox()
        self.source.addItems(TRIGGER_SOURCES)
        edge_form.addRow("Source", self.source)
        self.slope = QComboBox()
        self.slope.addItems(TRIGGER_SLOPES)
        edge_form.addRow("Slope", self.slope)
        self.coupling = QComboBox()
        self.coupling.addItems(TRIGGER_COUPLINGS)
        edge_form.addRow("Coupling", self.coupling)
        self.level = QLineEdit("1.0")
        edge_form.addRow("Level V", self.level)
        edge_buttons = QHBoxLayout()
        self.read_trigger_button = QPushButton("Read trigger")
        self.read_trigger_button.clicked.connect(self._read_trigger)
        edge_buttons.addWidget(self.read_trigger_button)
        self.apply_edge_button = QPushButton("Apply edge trigger")
        self.apply_edge_button.clicked.connect(self._apply_edge)
        edge_buttons.addWidget(self.apply_edge_button)
        edge_buttons.addStretch(1)
        edge_form.addRow(edge_buttons)
        hint = QLabel(
            "Only the EDGE trigger subset is migrated; other trigger types are read-only."
        )
        hint.setWordWrap(True)
        edge_form.addRow(hint)
        layout.addWidget(edge_group)

        horizontal_group = QGroupBox("Horizontal position")
        horizontal_form = QFormLayout(horizontal_group)
        self.horizontal_position = QLineEdit("0")
        horizontal_form.addRow("Position", self.horizontal_position)
        horizontal_buttons = QHBoxLayout()
        self.read_position_button = QPushButton("Read position")
        self.read_position_button.clicked.connect(self._read_position)
        horizontal_buttons.addWidget(self.read_position_button)
        self.set_position_button = QPushButton("Set position")
        self.set_position_button.clicked.connect(self._set_position)
        horizontal_buttons.addWidget(self.set_position_button)
        self.nudge_left_button = QPushButton("-0.1")
        self.nudge_left_button.clicked.connect(lambda: self._nudge(-0.1))
        horizontal_buttons.addWidget(self.nudge_left_button)
        self.nudge_right_button = QPushButton("+0.1")
        self.nudge_right_button.clicked.connect(lambda: self._nudge(0.1))
        horizontal_buttons.addWidget(self.nudge_right_button)
        self.center_button = QPushButton("Center")
        self.center_button.clicked.connect(self._center)
        horizontal_buttons.addWidget(self.center_button)
        horizontal_buttons.addStretch(1)
        horizontal_form.addRow(horizontal_buttons)
        layout.addWidget(horizontal_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("triggerStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self.state_label.setText("Disconnected")
        elif not was_connected:
            self._set_status("Connected; read trigger state/configuration to load values.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def _read_state(self) -> None:
        self._submit(
            self.backend.get_trigger_state,
            self._state_loaded,
            "Reading trigger state…",
        )

    def _state_loaded(self, result: object) -> None:
        self.state_label.setText(str(result))
        self._set_status(f"Trigger state: {result}")

    def _read_trigger(self) -> None:
        self._submit(
            self.backend.get_trigger_configuration,
            self._trigger_loaded,
            "Reading trigger configuration…",
        )

    def _trigger_loaded(self, result: object) -> None:
        configuration: TriggerConfiguration = result  # type: ignore[assignment]
        if configuration.mode:
            _set_combo_text(self.mode, configuration.mode)
        if configuration.source:
            _set_combo_text(self.source, configuration.source)
        if configuration.slope:
            _set_combo_text(self.slope, configuration.slope)
        if configuration.coupling:
            _set_combo_text(self.coupling, configuration.coupling)
        if configuration.level is not None:
            self.level.setText(f"{configuration.level:g}")
        elif configuration.raw_level:
            self.level.setText(configuration.raw_level)
        if configuration.trigger_type != "EDGE":
            self._set_status(
                f"Current trigger type is {configuration.trigger_type}; edge editing is limited."
            )
        else:
            self._set_status("Loaded edge trigger configuration")

    def _apply_edge(self) -> None:
        try:
            level = _parse_float(self.level.text(), "Trigger level")
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        source = self.source.currentText()
        slope = self.slope.currentText()
        coupling = self.coupling.currentText()
        mode = self.mode.currentText()

        def operation() -> tuple[TriggerConfiguration, str]:
            self.backend.configure_edge_trigger(
                source=source,
                slope=slope,
                coupling=coupling,
                mode=mode,
                level=level,
            )
            return (
                self.backend.get_trigger_configuration(),
                self.backend.get_trigger_state(),
            )

        self._submit(operation, self._edge_applied, "Applying edge trigger…")

    def _edge_applied(self, result: object) -> None:
        configuration, state = result  # type: ignore[misc]
        self._trigger_loaded(configuration)
        self.state_label.setText(str(state))
        self._set_status(f"Applied edge trigger; state {state}")

    def _read_position(self) -> None:
        self._submit(
            self.backend.get_horizontal_position,
            self._position_loaded,
            "Reading horizontal position…",
        )

    def _position_loaded(self, result: object) -> None:
        self.horizontal_position.setText(f"{float(result):g}")
        self._set_status(f"Horizontal position: {self.horizontal_position.text()}")

    def _set_position(self) -> None:
        try:
            value = _parse_float(self.horizontal_position.text(), "Horizontal position")
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        self._submit(
            lambda: self._set_and_read_position(value),
            self._position_loaded,
            "Setting horizontal position…",
        )

    def _set_and_read_position(self, value: float) -> float:
        self.backend.set_horizontal_position(value)
        return self.backend.get_horizontal_position()

    def _nudge(self, delta: float) -> None:
        self._submit(
            lambda: self.backend.nudge_horizontal_position(delta),
            self._position_loaded,
            f"Nudging horizontal position by {delta:g}…",
        )

    def _center(self) -> None:
        self._submit(
            lambda: self._set_and_read_position(0.0),
            self._position_loaded,
            "Centering horizontal position…",
        )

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
            self.read_state_button,
            self.read_trigger_button,
            self.apply_edge_button,
            self.read_position_button,
            self.set_position_button,
            self.nudge_left_button,
            self.nudge_right_button,
            self.center_button,
        ):
            button.setEnabled(enabled)
        for widget in (
            self.mode,
            self.source,
            self.slope,
            self.coupling,
            self.level,
            self.horizontal_position,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


def _parse_float(text: str, field_name: str) -> float:
    value = text.strip()
    if not value:
        raise ValueError(f"{field_name} must be numeric.")
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be numeric.") from exc


def _set_combo_text(combo: QComboBox, text: str) -> None:
    combo.setCurrentText(text)


__all__ = ["TriggerPage"]
