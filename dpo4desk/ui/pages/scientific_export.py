"""Scientific waveform export page for the DPO4Desk shell."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend
from ...workflows.acquisition_context import read_acquisition_context
from ...workflows.scientific_export import (
    ScientificExportResult,
    ScientificFormat,
    export_scientific_dataset,
)
from ..workers import BackendTaskRunner


class ScientificExportPage(QWidget):
    """Capture enabled channels and export NPZ/DPOZ data off the GUI thread."""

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
        self.last_result: ScientificExportResult | None = None
        self._build_ui()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        group = QGroupBox("Scientific export")
        form = QFormLayout(group)
        hint = QLabel(
            "Export enabled-channel waveforms to NumPy NPZ or a portable DPOZ archive. "
            "Capture, metadata collection and file writing run on the backend worker."
        )
        hint.setWordWrap(True)
        form.addRow(hint)

        self.format_combo = QComboBox()
        for label, value in (
            ("NumPy NPZ", ScientificFormat.NPZ.value),
            ("Portable DPOZ (ZIP + CSV + raw)", ScientificFormat.DPOZ.value),
        ):
            self.format_combo.addItem(label, value)
        form.addRow("Format", self.format_combo)

        self.points_combo = QComboBox()
        self.points_combo.addItem("Full record", None)
        for count in (1_000, 10_000, 100_000, 1_000_000):
            self.points_combo.addItem(f"{count:,} points", count)
        form.addRow("Record size", self.points_combo)

        self.compressed_checkbox = QCheckBox("Compress archive")
        form.addRow("Storage", self.compressed_checkbox)
        self.context_checkbox = QCheckBox("Acquisition settings and enabled measurements")
        self.context_checkbox.setChecked(True)
        form.addRow("Context", self.context_checkbox)

        path_row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setObjectName("scientificExportPath")
        path_row.addWidget(self.path, 1)
        self.browse_button = QPushButton("Choose…")
        self.browse_button.clicked.connect(self._browse)
        path_row.addWidget(self.browse_button)
        form.addRow("Output file", path_row)

        self.export_button = QPushButton("Export enabled channels")
        self.export_button.clicked.connect(self._export)
        form.addRow(self.export_button)
        layout.addWidget(group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("scientificExportStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self._set_status("Disconnected")
        elif not was_connected:
            self._set_status("Connected; choose an output file and export.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def _browse(self) -> None:
        export_format = ScientificFormat(str(self.format_combo.currentData()))
        suffix = ".npz" if export_format is ScientificFormat.NPZ else ".dpoz"
        file_filter = (
            "NumPy archive (*.npz)"
            if export_format is ScientificFormat.NPZ
            else "DPO scientific archive (*.dpoz)"
        )
        selected, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export scientific waveform data",
            self.path.text().strip() or f"dpo4desk_waveforms{suffix}",
            f"{file_filter};;All files (*)",
        )
        if selected:
            self.path.setText(selected)

    def _export(self) -> None:
        if self._closed or self._busy or not self._connected:
            return
        text = self.path.text().strip()
        if not text:
            self._set_status("Output path must not be empty", error=True)
            return
        export_format = ScientificFormat(str(self.format_combo.currentData()))
        suffix = ".npz" if export_format is ScientificFormat.NPZ else ".dpoz"
        path = Path(text).expanduser()
        if path.suffix.lower() not in {".npz", ".dpoz", ".zip"}:
            path = path.with_suffix(suffix)
            self.path.setText(str(path))
        point_count = self.points_combo.currentData()
        compressed = self.compressed_checkbox.isChecked()
        include_context = self.context_checkbox.isChecked()

        def operation() -> ScientificExportResult:
            waveforms = self.backend.read_enabled_waveforms(points=point_count)
            metadata: dict[str, object] = {
                "producer": "DPO4Desk",
                "scope_identity": str(self.backend.query_identity()),
            }
            if include_context:
                metadata["acquisition_context"] = read_acquisition_context(self.backend)
            return export_scientific_dataset(
                path,
                {waveform.source: waveform for waveform in waveforms},
                format=export_format,
                metadata=metadata,
                compressed=compressed,
            )

        self._submit(operation, self._export_finished, "Capturing and exporting…")

    def _export_finished(self, result: object) -> None:
        if not isinstance(result, ScientificExportResult):
            self._set_status("Scientific export returned an invalid result", error=True)
            return
        self.last_result = result
        self._set_status(
            f"Exported {result.trace_count} traces / {result.sample_count:,} samples to "
            f"{result.path} — {result.bytes_written / 1_000_000:.3f} MB in "
            f"{result.duration_s:.3f}s"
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
                self._set_status(f"Scientific export failed: {error}", error=True)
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
        for button in (self.browse_button, self.export_button):
            button.setEnabled(enabled)
        for widget in (
            self.format_combo,
            self.points_combo,
            self.compressed_checkbox,
            self.context_checkbox,
            self.path,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["ScientificExportPage"]
