"""Evidence bundle page for the DPO4Desk shell."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend
from ...workflows.evidence import (
    EvidenceBundleCancelled,
    EvidenceBundleResult,
    create_evidence_bundle,
)
from ...workflows.recipe import Recipe, RecipeResult
from ..workers import BackendTaskRunner


class EvidencePage(QWidget):
    """Capture screen/waveform/setup evidence for the latest recipe result."""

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
        self._recipe_result: RecipeResult | None = None
        self._recipe: Recipe | None = None
        self._cancel_event: threading.Event | None = None
        self.last_result: EvidenceBundleResult | None = None
        self._build_ui()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    @property
    def recipe_result(self) -> RecipeResult | None:
        return self._recipe_result

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.recipe_label = QLabel("No recipe result. Run a recipe first.")
        self.recipe_label.setWordWrap(True)
        layout.addWidget(self.recipe_label)

        controls = QHBoxLayout()
        self.screen_checkbox = QCheckBox("Scope PNG")
        self.screen_checkbox.setChecked(True)
        controls.addWidget(self.screen_checkbox)
        self.waveform_checkbox = QCheckBox("Waveforms")
        self.waveform_checkbox.setChecked(True)
        controls.addWidget(self.waveform_checkbox)
        self.setup_checkbox = QCheckBox("Scope setup")
        self.setup_checkbox.setChecked(True)
        controls.addWidget(self.setup_checkbox)
        controls.addWidget(QLabel("Points:"))
        self.points_combo = QComboBox()
        for label, value in (
            ("Full", None),
            ("1k", 1_000),
            ("10k", 10_000),
            ("100k", 100_000),
            ("1M", 1_000_000),
        ):
            self.points_combo.addItem(label, value)
        self.points_combo.setCurrentIndex(1)
        controls.addWidget(self.points_combo)
        controls.addStretch(1)
        layout.addLayout(controls)

        path_row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setObjectName("evidencePath")
        self.path.setPlaceholderText("Evidence bundle .dpoe path")
        path_row.addWidget(self.path, 1)
        self.browse_button = QPushButton("Browse…")
        self.browse_button.clicked.connect(self._browse)
        path_row.addWidget(self.browse_button)
        layout.addLayout(path_row)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Save evidence")
        self.save_button.clicked.connect(self._save)
        buttons.addWidget(self.save_button)
        self.cancel_button = QPushButton("Cancel evidence")
        self.cancel_button.clicked.connect(self._cancel)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.status_label = QLabel("Run a recipe to enable evidence capture.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_recipe_result(self, recipe_result: object, recipe: object | None = None) -> None:
        if not isinstance(recipe_result, RecipeResult):
            self.clear_result()
            return
        self._recipe_result = recipe_result
        self._recipe = recipe if isinstance(recipe, Recipe) else None
        self.recipe_label.setText(
            f"Recipe result: {recipe_result.recipe_name} / {recipe_result.state.value}"
        )
        self._set_status("Recipe result loaded; choose evidence contents and save.")
        self._update_controls()

    def clear_result(self) -> None:
        self._recipe_result = None
        self._recipe = None
        self.recipe_label.setText("No recipe result. Run a recipe first.")
        self._update_controls()

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self._busy and self._cancel_event is not None:
            self._cancel_event.set()
            self._set_status("Disconnected; cancelling evidence…", error=True)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        if self._cancel_event is not None:
            self._cancel_event.set()

    def _browse(self) -> None:
        selected, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save A18 evidence bundle",
            self.path.text().strip() or "evidence.dpoe",
            "DPO4Desk Evidence (*.dpoe);;All files (*)",
        )
        if selected:
            self.path.setText(selected)

    def _save(self) -> None:
        if self._closed or self._busy or not self._connected:
            return
        recipe_result = self._recipe_result
        if recipe_result is None:
            self._set_status("Run a recipe before saving evidence", error=True)
            return
        text = self.path.text().strip()
        if not text:
            self._set_status("Evidence path must not be empty", error=True)
            return
        output = Path(text).expanduser()
        if not output.suffix:
            output = output.with_suffix(".dpoe")
            self.path.setText(str(output))
        include_screen = self.screen_checkbox.isChecked()
        include_waveforms = self.waveform_checkbox.isChecked()
        include_setup = self.setup_checkbox.isChecked()
        point_count = self.points_combo.currentData()
        recipe = self._recipe
        cancel_event = threading.Event()
        self._cancel_event = cancel_event
        self._set_busy(True)
        self._set_status("Capturing and writing evidence…")

        def operation() -> EvidenceBundleResult:
            identity = self.backend.query_identity()
            if cancel_event.is_set():
                raise EvidenceBundleCancelled("Evidence capture cancelled")
            screen = self.backend.capture_screen_png() if include_screen else None
            if cancel_event.is_set():
                raise EvidenceBundleCancelled("Evidence capture cancelled")
            waveforms = None
            if include_waveforms:
                waveforms = {
                    trace.source: trace
                    for trace in self.backend.read_enabled_waveforms(points=point_count)
                }
            if cancel_event.is_set():
                raise EvidenceBundleCancelled("Evidence capture cancelled")
            setup_after = self.backend.read_scope_setup_string() if include_setup else None
            if cancel_event.is_set():
                raise EvidenceBundleCancelled("Evidence capture cancelled")
            return create_evidence_bundle(
                output,
                recipe_result=recipe_result,
                rule_result=None,
                screen_png=screen,
                waveforms=waveforms,
                scope_identity=str(identity),
                metadata={"producer": "DPO4Desk", "feature": "A18"},
                cancel=cancel_event,
                recipe=recipe,
                rule_set=None,
                setup_after=setup_after,
            )

        def success(result: object) -> None:
            self._busy = False
            self._cancel_event = None
            if self._closed:
                return
            if not isinstance(result, EvidenceBundleResult):
                self._set_status("Evidence worker returned an invalid result", error=True)
            else:
                self.last_result = result
                size_mib = result.size_bytes / (1024 * 1024)
                self._set_status(
                    f"Saved {result.path} — {result.artifact_count} artifacts, "
                    f"{size_mib:.2f} MiB, {result.metrics.total_s:.3f}s, "
                    f"SHA-256 {result.sha256[:12]}…"
                )
            self._update_controls()

        def failure(error: BaseException) -> None:
            self._busy = False
            self._cancel_event = None
            if self._closed:
                return
            if isinstance(error, EvidenceBundleCancelled):
                self._set_status("Evidence capture cancelled; no partial bundle was finalized.")
            else:
                self._set_status(f"Evidence failed: {error}", error=True)
            self._update_controls()

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._busy = False
            self._cancel_event = None
            self._set_status(f"Evidence failed: {exc}", error=True)
            self._update_controls()

    def _cancel(self) -> None:
        if self._cancel_event is None:
            return
        self._cancel_event.set()
        self.cancel_button.setEnabled(False)
        self._set_status(
            "Cancelling evidence… an active transfer is bounded by its backend timeout."
        )

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_controls()

    def _update_controls(self) -> None:
        editable = self._connected and not self._busy and not self._closed
        self.save_button.setEnabled(editable and self._recipe_result is not None)
        self.cancel_button.setEnabled(self._busy)
        self.browse_button.setEnabled(editable)
        self.path.setEnabled(editable)
        for widget in (
            self.screen_checkbox,
            self.waveform_checkbox,
            self.setup_checkbox,
            self.points_combo,
        ):
            widget.setEnabled(editable)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["EvidencePage"]
