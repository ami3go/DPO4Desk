"""Display settings page for the DPO4Desk shell."""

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
    QVBoxLayout,
    QWidget,
)

from ...backend import DisplayConfiguration, ScopeBackend
from ..workers import BackendTaskRunner

DISPLAY_PERSISTENCE_VALUES = (
    "AUTO",
    "MINIMUM",
    "INFINITE",
    "CLEAR",
    "0.5",
    "1",
    "2",
    "5",
    "10",
)


class DisplayPage(QWidget):
    """Read and apply display intensity, persistence and screen-message settings."""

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

        settings_group = QGroupBox("Display, persistence and screen text")
        form = QFormLayout(settings_group)
        self.backlight = QLineEdit("100")
        form.addRow("Contrast / backlight %", self.backlight)
        self.waveform_intensity = QLineEdit("100")
        form.addRow("Waveform intensity", self.waveform_intensity)
        self.graticule_intensity = QLineEdit("50")
        form.addRow("Graticule intensity", self.graticule_intensity)
        self.persistence = QComboBox()
        self.persistence.setEditable(True)
        self.persistence.addItems(DISPLAY_PERSISTENCE_VALUES)
        form.addRow("Persistence", self.persistence)
        self.message_text = QLineEdit("")
        form.addRow("Screen message", self.message_text)
        self.message_state = QCheckBox("Show screen message")
        form.addRow("Message state", self.message_state)
        hint = QLabel(
            "Intensity accepts a number or LOW/MEDIUM/HIGH. Persistence accepts "
            "AUTO, MINIMUM, INFINITE, CLEAR or a time value."
        )
        hint.setWordWrap(True)
        form.addRow(hint)
        buttons = QHBoxLayout()
        self.read_button = QPushButton("Read display settings")
        self.read_button.clicked.connect(self._read)
        buttons.addWidget(self.read_button)
        self.apply_button = QPushButton("Apply display settings")
        self.apply_button.clicked.connect(self._apply)
        buttons.addWidget(self.apply_button)
        self.clear_message_button = QPushButton("Clear screen message")
        self.clear_message_button.clicked.connect(self._clear_message)
        buttons.addWidget(self.clear_message_button)
        buttons.addStretch(1)
        form.addRow(buttons)
        layout.addWidget(settings_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("displayStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self._set_status("Disconnected")
        elif not was_connected:
            self._set_status("Connected; read display settings to load values.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def _read(self) -> None:
        self._submit(
            self.backend.get_display_settings,
            self._settings_loaded,
            "Reading display settings…",
        )

    def _settings_loaded(self, result: object) -> None:
        configuration: DisplayConfiguration = result  # type: ignore[assignment]
        self.backlight.setText(configuration.backlight or "")
        self.waveform_intensity.setText(configuration.waveform or "")
        self.graticule_intensity.setText(configuration.graticule or "")
        if configuration.persistence is not None:
            self.persistence.setCurrentText(configuration.persistence)
        self.message_text.setText(configuration.message_text or "")
        if configuration.message_state is not None:
            self.message_state.setChecked(configuration.message_state)
        self._set_status("Loaded display settings")

    def _apply(self) -> None:
        configuration = DisplayConfiguration(
            backlight=_optional_text(self.backlight.text()),
            waveform=_optional_text(self.waveform_intensity.text()),
            graticule=_optional_text(self.graticule_intensity.text()),
            persistence=_optional_text(self.persistence.currentText()),
            message_text=_optional_text(self.message_text.text()),
            message_state=self.message_state.isChecked(),
        )

        def operation() -> DisplayConfiguration:
            self.backend.apply_display_settings(configuration)
            return self.backend.get_display_settings()

        self._submit(operation, self._settings_loaded, "Applying display settings…")

    def _clear_message(self) -> None:
        def operation() -> DisplayConfiguration:
            self.backend.clear_display_message()
            return self.backend.get_display_settings()

        self._submit(operation, self._settings_loaded, "Clearing screen message…")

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
            self.read_button,
            self.apply_button,
            self.clear_message_button,
        ):
            button.setEnabled(enabled)
        for widget in (
            self.backlight,
            self.waveform_intensity,
            self.graticule_intensity,
            self.persistence,
            self.message_text,
            self.message_state,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


def _optional_text(value: str) -> str | None:
    return value.strip() or None


__all__ = ["DisplayPage"]
