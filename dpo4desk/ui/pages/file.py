"""Local file export and scope-settings page for the DPO4Desk shell."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend, SettingsRestoreResult
from ...config import FileNaming, build_output_path
from ...preferences import GuiPreferences
from ..workers import BackendTaskRunner


class FilePage(QWidget):
    """Save screenshots/CSV/settings files and restore validated settings."""

    status_message = Signal(str)

    def __init__(
        self,
        backend: ScopeBackend,
        runner: BackendTaskRunner,
        preferences: GuiPreferences,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend
        self.runner = runner
        self.preferences = preferences
        self._busy = False
        self._closed = False
        self._connected = bool(backend.connected)
        self.last_restore_result: SettingsRestoreResult | None = None
        self._build_ui()
        self._refresh_default_paths()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        files_group = QGroupBox("Output files")
        files_form = QFormLayout(files_group)
        folder_row = QHBoxLayout()
        self.output_folder = QLineEdit(self.preferences.output_folder)
        self.output_folder.setObjectName("fileOutputFolder")
        folder_row.addWidget(self.output_folder, 1)
        self.browse_folder_button = QPushButton("Browse…")
        self.browse_folder_button.clicked.connect(self._browse_folder)
        folder_row.addWidget(self.browse_folder_button)
        self.refresh_paths_button = QPushButton("Refresh paths")
        self.refresh_paths_button.clicked.connect(self._refresh_default_paths)
        folder_row.addWidget(self.refresh_paths_button)
        files_form.addRow("Output folder", folder_row)

        self.png_path = QLineEdit()
        self.png_path.setObjectName("filePngPath")
        png_row = QHBoxLayout()
        png_row.addWidget(self.png_path, 1)
        self.save_png_button = QPushButton("Save PNG")
        self.save_png_button.clicked.connect(self._save_png)
        png_row.addWidget(self.save_png_button)
        files_form.addRow("Screenshot", png_row)

        self.csv_path = QLineEdit()
        self.csv_path.setObjectName("fileCsvPath")
        csv_row = QHBoxLayout()
        csv_row.addWidget(self.csv_path, 1)
        self.save_csv_button = QPushButton("Save CSV")
        self.save_csv_button.clicked.connect(self._save_csv)
        csv_row.addWidget(self.save_csv_button)
        files_form.addRow("Waveforms", csv_row)

        self.settings_path = QLineEdit()
        self.settings_path.setObjectName("fileSettingsPath")
        settings_row = QHBoxLayout()
        settings_row.addWidget(self.settings_path, 1)
        self.save_settings_button = QPushButton("Save settings")
        self.save_settings_button.clicked.connect(self._save_settings)
        settings_row.addWidget(self.save_settings_button)
        files_form.addRow("Scope settings", settings_row)
        hint = QLabel(
            "Paths are generated from the saved naming preferences when refreshed. "
            "Existing files require explicit overwrite confirmation."
        )
        hint.setWordWrap(True)
        files_form.addRow(hint)
        layout.addWidget(files_group)

        restore_group = QGroupBox("Restore scope settings")
        restore_form = QFormLayout(restore_group)
        restore_row = QHBoxLayout()
        self.restore_path = QLineEdit()
        self.restore_path.setObjectName("fileRestorePath")
        restore_row.addWidget(self.restore_path, 1)
        self.browse_restore_button = QPushButton("Browse…")
        self.browse_restore_button.clicked.connect(self._browse_restore)
        restore_row.addWidget(self.browse_restore_button)
        restore_form.addRow("Settings JSON", restore_row)
        self.confirm_restore = QCheckBox(
            "I confirm restoring this validated settings file into the connected scope"
        )
        restore_form.addRow(self.confirm_restore)
        self.restore_button = QPushButton("Restore settings")
        self.restore_button.clicked.connect(self._apply_settings)
        restore_form.addRow(self.restore_button)
        restore_hint = QLabel(
            "Restoring changes instrument state and can be disruptive. The legacy "
            "factory-default restore is not migrated in this slice pending safety review."
        )
        restore_hint.setWordWrap(True)
        restore_form.addRow(restore_hint)
        layout.addWidget(restore_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("fileStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self._set_status("Disconnected")
        elif not was_connected:
            self._set_status("Connected; choose files and save or restore.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def collect_preferences(self, preferences: GuiPreferences) -> None:
        preferences.output_folder = self.output_folder.text().strip()

    def _refresh_default_paths(self) -> None:
        folder = self.output_folder.text().strip()
        preferences = self.preferences
        png_naming = FileNaming(
            prefix=preferences.png_prefix,
            base=preferences.png_base,
            extension=".png",
            fallback="screen",
            add_timestamp=preferences.png_add_timestamp,
        )
        csv_naming = FileNaming(
            prefix=preferences.csv_prefix,
            base=preferences.csv_base,
            extension=".csv",
            fallback="waveform",
            add_timestamp=preferences.csv_add_timestamp,
        )
        settings_naming = FileNaming(
            prefix=preferences.settings_prefix,
            base=preferences.settings_base,
            extension=".json",
            fallback="setup",
            add_timestamp=preferences.settings_add_timestamp,
        )
        self.png_path.setText(str(build_output_path(folder, png_naming)))
        self.csv_path.setText(str(build_output_path(folder, csv_naming)))
        self.settings_path.setText(str(build_output_path(folder, settings_naming)))
        self._set_status("Default output paths refreshed")

    def _browse_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Choose output folder",
            self.output_folder.text().strip() or str(Path.cwd()),
        )
        if not selected:
            return
        self.output_folder.setText(selected)
        self._refresh_default_paths()

    def _browse_restore(self) -> None:
        selected, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Choose scope settings JSON",
            str(Path(self.restore_path.text().strip() or Path.cwd())),
            "JSON files (*.json);;All files (*.*)",
        )
        if selected:
            self.restore_path.setText(selected)

    def _save_png(self) -> None:
        target = self._path_from_field(self.png_path, "Screenshot path")
        if target is None:
            return
        if not self._confirm_overwrite(target):
            self._set_status("Screenshot save cancelled")
            return
        self._submit(
            lambda: self.backend.save_screen_png(target),
            lambda result: self._file_saved("PNG", result),
            "Saving screenshot…",
        )

    def _save_csv(self) -> None:
        target = self._path_from_field(self.csv_path, "Waveform CSV path")
        if target is None:
            return
        if not self._confirm_overwrite(target):
            self._set_status("Waveform CSV save cancelled")
            return
        self._submit(
            lambda: self.backend.save_waveforms_csv(target),
            lambda result: self._file_saved("CSV", result),
            "Saving waveform CSV…",
        )

    def _save_settings(self) -> None:
        target = self._path_from_field(self.settings_path, "Scope settings path")
        if target is None:
            return
        if not self._confirm_overwrite(target):
            self._set_status("Scope settings save cancelled")
            return
        self._submit(
            lambda: self.backend.save_scope_settings(target, overwrite=True),
            lambda result: self._file_saved("Settings", result),
            "Saving scope settings…",
        )

    def _apply_settings(self) -> None:
        if not self.confirm_restore.isChecked():
            self._set_status("Check the restore confirmation box first", error=True)
            return
        target = self._path_from_field(self.restore_path, "Restore settings path")
        if target is None:
            return
        self._submit(
            lambda: self.backend.apply_scope_settings(target, wait_complete=False),
            self._settings_restored,
            "Restoring scope settings…",
        )

    def _path_from_field(self, field: QLineEdit, label: str) -> Path | None:
        text = field.text().strip()
        if not text:
            self._set_status(f"{label} must not be empty", error=True)
            return None
        return Path(text).expanduser()

    def _confirm_overwrite(self, target: Path) -> bool:
        if not target.exists():
            return True
        answer = QMessageBox.question(
            self,
            "Overwrite existing file?",
            f"{target} already exists. Overwrite it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _file_saved(self, kind: str, result: object) -> None:
        path = Path(str(result))
        if kind == "PNG":
            self.png_path.setText(str(path))
        elif kind == "CSV":
            self.csv_path.setText(str(path))
        elif kind == "Settings":
            self.settings_path.setText(str(path))
        self._set_status(f"{kind} saved: {path}")

    def _settings_restored(self, result: object) -> None:
        restored: SettingsRestoreResult = result  # type: ignore[assignment]
        self.last_restore_result = restored
        instrument = restored.instrument or "unknown instrument"
        self._set_status(f"Settings restored for {instrument}")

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
            self.browse_folder_button,
            self.refresh_paths_button,
            self.save_png_button,
            self.save_csv_button,
            self.save_settings_button,
            self.browse_restore_button,
            self.restore_button,
        ):
            button.setEnabled(enabled)
        for widget in (
            self.output_folder,
            self.png_path,
            self.csv_path,
            self.settings_path,
            self.restore_path,
            self.confirm_restore,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["FilePage"]
