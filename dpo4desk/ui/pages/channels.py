"""Channel labels and configuration page for the DPO4Desk shell."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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

from ...backend import ChannelConfiguration, MathConfiguration, ScopeBackend
from ..workers import BackendTaskRunner


class ChannelsPage(QWidget):
    """Read and apply CH1..CH4 labels and per-channel configuration."""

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
        self.channel_labels: dict[int, QLineEdit] = {}
        self._build_ui()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        labels_group = QGroupBox("Channel labels")
        labels_form = QFormLayout(labels_group)
        for channel in range(1, 5):
            edit = QLineEdit()
            edit.setMaxLength(30)
            self.channel_labels[channel] = edit
            labels_form.addRow(f"CH{channel} label", edit)
        label_buttons = QHBoxLayout()
        self.read_labels_button = QPushButton("Read labels")
        self.read_labels_button.clicked.connect(self._read_labels)
        label_buttons.addWidget(self.read_labels_button)
        self.apply_labels_button = QPushButton("Apply labels")
        self.apply_labels_button.clicked.connect(self._apply_labels)
        label_buttons.addWidget(self.apply_labels_button)
        label_buttons.addStretch(1)
        labels_form.addRow(label_buttons)
        layout.addWidget(labels_group)

        config_group = QGroupBox("Channel configuration")
        config_form = QFormLayout(config_group)
        self.config_channel = QSpinBox()
        self.config_channel.setRange(1, 4)
        self.config_channel.setValue(1)
        config_form.addRow("Channel", self.config_channel)
        self.config_display = QCheckBox("Show selected channel")
        self.config_display.setChecked(True)
        config_form.addRow("Display", self.config_display)
        self.config_scale = QLineEdit("1.0")
        config_form.addRow("Vertical scale V/div", self.config_scale)
        self.config_position = QLineEdit("0")
        config_form.addRow("Vertical position div", self.config_position)
        self.config_offset = QLineEdit("0")
        config_form.addRow("Vertical offset V", self.config_offset)
        self.config_coupling = QComboBox()
        self.config_coupling.setEditable(True)
        self.config_coupling.addItems(["DC", "AC", "GND"])
        config_form.addRow("Coupling", self.config_coupling)
        self.config_bandwidth = QComboBox()
        self.config_bandwidth.setEditable(True)
        self.config_bandwidth.addItems(["", "FULL", "20E6", "250E6"])
        config_form.addRow("Bandwidth", self.config_bandwidth)
        self.config_invert = QCheckBox("Invert waveform")
        config_form.addRow("Invert", self.config_invert)
        self.config_probe_gain = QLineEdit("")
        config_form.addRow("Probe gain", self.config_probe_gain)
        hint = QLabel(
            "Blank optional fields are skipped. Bandwidth and probe options depend "
            "on the connected scope firmware and probe type."
        )
        hint.setWordWrap(True)
        config_form.addRow(hint)
        config_buttons = QHBoxLayout()
        self.read_config_button = QPushButton("Read channel config")
        self.read_config_button.clicked.connect(self._read_channel_config)
        config_buttons.addWidget(self.read_config_button)
        self.apply_config_button = QPushButton("Apply channel config")
        self.apply_config_button.clicked.connect(self._apply_channel_config)
        config_buttons.addWidget(self.apply_config_button)
        config_buttons.addStretch(1)
        config_form.addRow(config_buttons)
        layout.addWidget(config_group)

        math_group = QGroupBox("Math channel configuration")
        math_form = QFormLayout(math_group)
        self.math_display = QCheckBox("Show MATH waveform")
        math_form.addRow("Display", self.math_display)
        self.math_define = QLineEdit("CH1+CH2")
        math_form.addRow("Define expression", self.math_define)
        self.math_scale = QLineEdit("")
        math_form.addRow("Vertical scale", self.math_scale)
        self.math_position = QLineEdit("")
        math_form.addRow("Vertical position", self.math_position)
        math_hint = QLabel(
            "Uses MATH:DEFINE plus MATH:VERTICAL scale/position. Example expressions: "
            "CH1+CH2, CH1-CH2, CH1*CH2."
        )
        math_hint.setWordWrap(True)
        math_form.addRow(math_hint)
        math_buttons = QHBoxLayout()
        self.read_math_button = QPushButton("Read math config")
        self.read_math_button.clicked.connect(self._read_math_config)
        math_buttons.addWidget(self.read_math_button)
        self.apply_math_button = QPushButton("Apply math config")
        self.apply_math_button.clicked.connect(self._apply_math_config)
        math_buttons.addWidget(self.apply_math_button)
        math_buttons.addStretch(1)
        math_form.addRow(math_buttons)
        layout.addWidget(math_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("channelsStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            for edit in self.channel_labels.values():
                edit.clear()
        elif not was_connected:
            self._set_status(
                "Connected; read labels, channel configuration or MATH configuration to "
                "load values."
            )
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def _read_labels(self) -> None:
        self._submit(
            self._read_labels_operation,
            self._labels_loaded,
            "Reading CH1..CH4 labels…",
        )

    def _read_labels_operation(self) -> tuple[str, ...]:
        return tuple(self.backend.get_channel_label(channel) for channel in range(1, 5))

    def _apply_labels(self) -> None:
        labels = {channel: edit.text().strip() for channel, edit in self.channel_labels.items()}

        def operation() -> tuple[str, ...]:
            return tuple(
                self.backend.set_channel_label(channel, labels[channel]) for channel in range(1, 5)
            )

        self._submit(operation, self._labels_loaded, "Applying CH1..CH4 labels…")

    def _labels_loaded(self, result: object) -> None:
        values = tuple(str(value) for value in result)  # type: ignore[union-attr]
        if len(values) != 4:
            self._set_status("Backend returned an unexpected channel-label count", error=True)
            return
        for channel, label in enumerate(values, start=1):
            self.channel_labels[channel].setText(label)
        self._set_status("Loaded CH1..CH4 labels")

    def _read_channel_config(self) -> None:
        channel = self.config_channel.value()
        self._submit(
            lambda: self.backend.get_channel_configuration(channel),
            self._channel_config_loaded,
            f"Reading CH{channel} configuration…",
        )

    def _apply_channel_config(self) -> None:
        try:
            configuration = ChannelConfiguration(
                channel=self.config_channel.value(),
                display=self.config_display.isChecked(),
                scale=_optional_float(self.config_scale.text(), "Vertical scale"),
                position=_optional_float(self.config_position.text(), "Vertical position"),
                offset=_optional_float(self.config_offset.text(), "Vertical offset"),
                coupling=_optional_text(self.config_coupling.currentText()),
                bandwidth=_optional_text(self.config_bandwidth.currentText()),
                invert=self.config_invert.isChecked(),
                probe_gain=_optional_float(self.config_probe_gain.text(), "Probe gain"),
            )
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return

        def operation() -> ChannelConfiguration:
            self.backend.configure_channel(configuration)
            return self.backend.get_channel_configuration(configuration.channel)

        self._submit(
            operation,
            self._channel_config_loaded,
            f"Applying CH{configuration.channel} configuration…",
        )

    def _channel_config_loaded(self, result: object) -> None:
        configuration: ChannelConfiguration = result  # type: ignore[assignment]
        if configuration.display is not None:
            self.config_display.setChecked(configuration.display)
        self.config_scale.setText(_format_optional_float(configuration.scale))
        self.config_position.setText(_format_optional_float(configuration.position))
        self.config_offset.setText(_format_optional_float(configuration.offset))
        _set_optional_combo_text(self.config_coupling, configuration.coupling)
        _set_optional_combo_text(self.config_bandwidth, configuration.bandwidth)
        if configuration.invert is not None:
            self.config_invert.setChecked(configuration.invert)
        self.config_probe_gain.setText(_format_optional_float(configuration.probe_gain))
        self._set_status(f"Loaded CH{configuration.channel} configuration")

    def _read_math_config(self) -> None:
        self._submit(
            self.backend.get_math_configuration,
            self._math_config_loaded,
            "Reading MATH configuration…",
        )

    def _apply_math_config(self) -> None:
        try:
            configuration = MathConfiguration(
                display=self.math_display.isChecked(),
                define=_optional_text(self.math_define.text()),
                scale=_optional_float(self.math_scale.text(), "MATH scale"),
                position=_optional_float(self.math_position.text(), "MATH position"),
            )
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return

        def operation() -> MathConfiguration:
            self.backend.configure_math(configuration)
            return self.backend.get_math_configuration()

        self._submit(operation, self._math_config_loaded, "Applying MATH configuration…")

    def _math_config_loaded(self, result: object) -> None:
        configuration: MathConfiguration = result  # type: ignore[assignment]
        if configuration.display is not None:
            self.math_display.setChecked(configuration.display)
        self.math_define.setText(configuration.define or "")
        self.math_scale.setText(_format_optional_float(configuration.scale))
        self.math_position.setText(_format_optional_float(configuration.position))
        self._set_status("Loaded MATH configuration")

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
            self.read_labels_button,
            self.apply_labels_button,
            self.read_config_button,
            self.apply_config_button,
            self.read_math_button,
            self.apply_math_button,
        ):
            button.setEnabled(enabled)
        for edit in self.channel_labels.values():
            edit.setEnabled(enabled)
        for widget in (
            self.config_channel,
            self.config_display,
            self.config_scale,
            self.config_position,
            self.config_offset,
            self.config_coupling,
            self.config_bandwidth,
            self.config_invert,
            self.config_probe_gain,
            self.math_display,
            self.math_define,
            self.math_scale,
            self.math_position,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


def _optional_float(text: str, field_name: str) -> float | None:
    value = text.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be numeric or blank.") from exc


def _optional_text(value: str) -> str | None:
    text = value.strip()
    return text or None


def _format_optional_float(value: float | None) -> str:
    return "" if value is None else f"{value:g}"


def _set_optional_combo_text(combo: QComboBox, value: str | None) -> None:
    if value is None:
        combo.setEditText("")
    else:
        combo.setCurrentText(value)


__all__ = ["ChannelsPage"]
