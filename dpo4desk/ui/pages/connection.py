"""Connection page for the DPO4Desk composition shell."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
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

from ...backend import (
    BackendCapabilities,
    EthernetProtocol,
    InstrumentIdentity,
    ScopeBackend,
)
from ...preferences import GuiPreferences
from ..workers import BackendTaskRunner


class ConnectionPage(QWidget):
    """Select a resource, connect to the backend and show basic identity data."""

    connected_changed = Signal(bool)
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
        self._busy = False
        self._build_ui()
        if preferences is not None:
            self.apply_preferences(preferences)
        self._update_controls()
        self._initial_refresh_timer = QTimer(self)
        self._initial_refresh_timer.setSingleShot(True)
        self._initial_refresh_timer.timeout.connect(self.refresh_resources)
        self._initial_refresh_timer.start(0)

    def apply_preferences(self, preferences: GuiPreferences) -> None:
        """Populate connection controls from persisted GUI preferences."""
        try:
            timeout = int(preferences.timeout_ms)
        except (TypeError, ValueError):
            timeout = self.timeout.value()
        self.timeout.setValue(max(self.timeout.minimum(), min(self.timeout.maximum(), timeout)))
        self.eth_host.setText(preferences.ethernet_host)
        try:
            port = int(preferences.ethernet_port)
        except (TypeError, ValueError):
            port = self.eth_port.value()
        self.eth_port.setValue(max(self.eth_port.minimum(), min(self.eth_port.maximum(), port)))
        index = self.eth_protocol.findText(preferences.ethernet_protocol)
        if index >= 0:
            self.eth_protocol.setCurrentIndex(index)
        resource = preferences.visa_resource.strip()
        if resource:
            self.resource.setEditText(resource)

    def collect_preferences(self, preferences: GuiPreferences) -> None:
        """Copy the page's connection choices back into persisted preferences."""
        preferences.visa_resource = self.resource.currentText().strip()
        preferences.timeout_ms = str(self.timeout.value())
        preferences.ethernet_host = self.eth_host.text().strip()
        preferences.ethernet_port = str(self.eth_port.value())
        preferences.ethernet_protocol = self.eth_protocol.currentText()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        connection_group = QGroupBox("Instrument connection")
        connection_form = QFormLayout(connection_group)

        resource_row = QHBoxLayout()
        self.resource = QComboBox()
        self.resource.setEditable(True)
        self.resource.setObjectName("connectionResource")
        self.resource.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        resource_row.addWidget(self.resource, 1)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh_resources)
        resource_row.addWidget(self.refresh_button)
        connection_form.addRow("VISA resource", resource_row)

        self.timeout = QSpinBox()
        self.timeout.setRange(100, 600_000)
        self.timeout.setValue(20_000)
        self.timeout.setSuffix(" ms")
        connection_form.addRow("Timeout", self.timeout)

        ethernet_row = QHBoxLayout()
        self.eth_host = QLineEdit()
        self.eth_host.setPlaceholderText("192.168.1.100 or scope hostname")
        ethernet_row.addWidget(self.eth_host, 1)
        self.eth_protocol = QComboBox()
        self.eth_protocol.addItem("VXI-11 / INSTR", EthernetProtocol.VXI11)
        self.eth_protocol.addItem("Raw SOCKET", EthernetProtocol.SOCKET)
        ethernet_row.addWidget(self.eth_protocol)
        self.eth_port = QSpinBox()
        self.eth_port.setRange(1, 65535)
        self.eth_port.setValue(4000)
        ethernet_row.addWidget(self.eth_port)
        self.use_ethernet_button = QPushButton("Use Ethernet resource")
        self.use_ethernet_button.clicked.connect(self._use_ethernet_resource)
        ethernet_row.addWidget(self.use_ethernet_button)
        connection_form.addRow("Ethernet", ethernet_row)

        buttons = QHBoxLayout()
        self.connect_button = QPushButton("Connect")
        self.connect_button.clicked.connect(self._connect)
        buttons.addWidget(self.connect_button)
        self.disconnect_button = QPushButton("Disconnect")
        self.disconnect_button.clicked.connect(self._disconnect)
        buttons.addWidget(self.disconnect_button)
        buttons.addStretch(1)
        connection_form.addRow(buttons)

        self.identity_label = QLabel("Not connected")
        self.identity_label.setObjectName("connectionIdentity")
        self.identity_label.setWordWrap(True)
        self.identity_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        connection_form.addRow("Identity", self.identity_label)

        self.capabilities_label = QLabel("")
        self.capabilities_label.setWordWrap(True)
        connection_form.addRow("Capabilities", self.capabilities_label)
        layout.addWidget(connection_group)

        preview_group = QGroupBox("Screen preview")
        preview_layout = QVBoxLayout(preview_group)
        capture_row = QHBoxLayout()
        self.capture_button = QPushButton("Capture screen")
        self.capture_button.clicked.connect(self._capture_screen)
        capture_row.addWidget(self.capture_button)
        capture_row.addStretch(1)
        preview_layout.addLayout(capture_row)
        self.preview_label = QLabel("No capture yet")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumSize(320, 180)
        self.preview_label.setObjectName("connectionPreview")
        preview_layout.addWidget(self.preview_label)
        layout.addWidget(preview_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("connectionStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def refresh_resources(self) -> None:
        self._submit(
            self.backend.list_resources,
            self._resources_loaded,
            "Listing VISA resources…",
        )

    def _resources_loaded(self, result: object) -> None:
        resources = tuple(str(resource) for resource in result) if result else ()
        current = self.resource.currentText().strip()
        self.resource.clear()
        for resource in resources:
            self.resource.addItem(resource)
        if current:
            self.resource.setEditText(current)
        elif resources:
            self.resource.setCurrentIndex(0)
        self._set_status(
            f"{len(resources)} resource(s) found" if resources else "No resources found"
        )

    def _use_ethernet_resource(self) -> None:
        host = self.eth_host.text().strip()
        if not host:
            self._set_status("Ethernet host must not be empty", error=True)
            return
        protocol = self.eth_protocol.currentData()
        try:
            resource = self.backend.build_resource(
                host,
                protocol=protocol,
                port=self.eth_port.value(),
            )
        except Exception as exc:  # noqa: BLE001 - show backend failure inline.
            self._set_status(str(exc), error=True)
            return
        self.resource.setEditText(resource)
        self._set_status(f"Ethernet resource: {resource}")

    def _connect(self) -> None:
        resource = self.resource.currentText().strip()
        if not resource:
            self._set_status("VISA resource must not be empty", error=True)
            return
        timeout = self.timeout.value()

        def operation() -> tuple[InstrumentIdentity, BackendCapabilities]:
            identity = self.backend.connect(resource, timeout_ms=timeout)
            capabilities = self.backend.capabilities()
            return identity, capabilities

        self._submit(operation, self._connected, "Connecting…")

    def _connected(self, result: object) -> None:
        identity, capabilities = result  # type: ignore[misc]
        self.identity_label.setText(str(identity))
        channel_text = ", ".join(str(channel) for channel in capabilities.channels)
        self.capabilities_label.setText(
            f"{capabilities.name} · model {capabilities.model or 'unknown'} · "
            f"channels {channel_text}"
        )
        self._set_status(f"Connected to {identity}")
        self.connected_changed.emit(True)
        self._update_controls()

    def _disconnect(self) -> None:
        self._submit(self.backend.disconnect, self._disconnected, "Disconnecting…")

    def _disconnected(self, _result: object) -> None:
        self.identity_label.setText("Not connected")
        self.capabilities_label.setText("")
        self.preview_label.clear()
        self.preview_label.setText("No capture yet")
        self._set_status("Disconnected")
        self.connected_changed.emit(False)
        self._update_controls()

    def _capture_screen(self) -> None:
        self._submit(self.backend.capture_screen_png, self._screen_captured, "Capturing screen…")

    def _screen_captured(self, result: object) -> None:
        payload = bytes(result) if isinstance(result, (bytes, bytearray)) else b""
        pixmap = QPixmap()
        if not payload or not pixmap.loadFromData(payload, "PNG"):
            self._set_status("Backend returned an invalid PNG image", error=True)
            return
        self.preview_label.setPixmap(
            pixmap.scaled(
                480,
                300,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self._set_status("Screen captured")

    def _submit(self, operation, on_success, busy_message: str) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._set_status(busy_message)

        def success(result: object) -> None:
            self._set_busy(False)
            on_success(result)
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._set_busy(False)
            self._set_status(str(error), error=True)
            self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._set_busy(False)
            self._set_status(str(exc), error=True)

    def shutdown(self) -> None:
        """Stop scheduled refresh work before the owning window closes."""
        self._initial_refresh_timer.stop()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_controls()

    def _update_controls(self) -> None:
        connected = bool(self.backend.connected)
        editable = not self._busy
        self.refresh_button.setEnabled(editable)
        self.connect_button.setEnabled(editable and not connected)
        self.disconnect_button.setEnabled(editable and connected)
        self.capture_button.setEnabled(editable and connected)
        self.use_ethernet_button.setEnabled(editable)
        self.timeout.setEnabled(editable)
        self.eth_host.setEnabled(editable)
        self.eth_protocol.setEnabled(editable)
        self.eth_port.setEnabled(editable)
        self.resource.setEnabled(editable)
        if not connected:
            self.preview_label.clear()
            self.preview_label.setText("No capture yet")

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)
