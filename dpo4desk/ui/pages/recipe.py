"""Recipe load/run page for the DPO4Desk shell."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...backend import ScopeBackend
from ...workflows.recipe import (
    Recipe,
    RecipeResult,
    RecipeRunState,
    RecipeSequencer,
    recipe_from_mapping,
    recipe_to_mapping,
)
from ...workflows.recipe_target import BackendRecipeTarget
from ..workers import BackendTaskRunner


class _RecipeProgress(QObject):
    step_started = Signal(int, object)
    step_finished = Signal(object)


class RecipePage(QWidget):
    """Load a JSON recipe, run it on the backend worker and show step progress."""

    status_message = Signal(str)
    recipe_finished = Signal(object, object)

    def __init__(
        self,
        backend: ScopeBackend,
        runner: BackendTaskRunner,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.backend = backend
        self.runner = runner
        self._closed = False
        self._connected = bool(backend.connected)
        self._running = False
        self.recipe: Recipe | None = None
        self.last_result: RecipeResult | None = None
        self._sequencer: RecipeSequencer | None = None
        self._progress = _RecipeProgress(self)
        self._progress.step_started.connect(self._on_step_started)
        self._progress.step_finished.connect(self._on_step_finished)
        self._build_ui()
        self._update_controls()

    @property
    def running(self) -> bool:
        return self._running

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        path_row = QHBoxLayout()
        self.recipe_path = QLineEdit()
        self.recipe_path.setPlaceholderText("Recipe JSON path")
        path_row.addWidget(self.recipe_path, 1)
        self.load_button = QPushButton("Load recipe")
        self.load_button.clicked.connect(self._load_clicked)
        path_row.addWidget(self.load_button)
        self.browse_load_button = QPushButton("Browse…")
        self.browse_load_button.clicked.connect(self._browse_load)
        path_row.addWidget(self.browse_load_button)
        self.save_button = QPushButton("Save recipe")
        self.save_button.clicked.connect(self._save_clicked)
        path_row.addWidget(self.save_button)
        layout.addLayout(path_row)

        self.recipe_info = QLabel("No recipe loaded")
        self.recipe_info.setWordWrap(True)
        layout.addWidget(self.recipe_info)

        self.steps_table = QTableWidget(0, 4)
        self.steps_table.setObjectName("recipeStepsTable")
        self.steps_table.setHorizontalHeaderLabels(["#", "Name", "Method", "Status"])
        self.steps_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.steps_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.steps_table.verticalHeader().setVisible(False)
        layout.addWidget(self.steps_table, 1)

        buttons = QHBoxLayout()
        self.run_button = QPushButton("Run recipe")
        self.run_button.clicked.connect(self._run)
        buttons.addWidget(self.run_button)
        self.pause_button = QPushButton("Pause")
        self.pause_button.clicked.connect(self._pause)
        buttons.addWidget(self.pause_button)
        self.resume_button = QPushButton("Resume")
        self.resume_button.clicked.connect(self._resume)
        buttons.addWidget(self.resume_button)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("recipeStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        if not self._connected and self._running and self._sequencer is not None:
            self._sequencer.cancel()
            self._set_status("Disconnected; cancelling recipe…", error=True)
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True
        if self._running and self._sequencer is not None:
            self._sequencer.cancel()

    def load_recipe_file(self, path: str | Path) -> bool:
        target = Path(path).expanduser()
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
            recipe = recipe_from_mapping(payload)
        except (OSError, ValueError) as exc:
            self._set_status(f"Could not load recipe: {exc}", error=True)
            return False
        self.recipe = recipe
        self.recipe_path.setText(str(target))
        self.recipe_info.setText(
            f"{recipe.name} · version {recipe.version} · {len(recipe.steps)} step(s)"
        )
        self._populate_table(recipe)
        self._set_status(f"Loaded recipe {recipe.name}")
        self._update_controls()
        return True

    def save_recipe_file(self, path: str | Path) -> bool:
        if self.recipe is None:
            self._set_status("No recipe is loaded", error=True)
            return False
        target = Path(path).expanduser()
        try:
            target.write_text(
                json.dumps(recipe_to_mapping(self.recipe), indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            self._set_status(f"Could not save recipe: {exc}", error=True)
            return False
        self.recipe_path.setText(str(target))
        self._set_status(f"Saved recipe to {target}")
        return True

    def _populate_table(self, recipe: Recipe) -> None:
        self.steps_table.setRowCount(len(recipe.steps))
        for row, step in enumerate(recipe.steps):
            method = step.method or ("delay" if step.delay_s is not None else "")
            values = (str(row + 1), step.name, method, "Pending")
            for column, value in enumerate(values):
                self.steps_table.setItem(row, column, QTableWidgetItem(value))

    def _set_row_status(self, row: int, text: str) -> None:
        if 0 <= row < self.steps_table.rowCount():
            item = self.steps_table.item(row, 3)
            if item is None:
                self.steps_table.setItem(row, 3, QTableWidgetItem(text))
            else:
                item.setText(text)

    def _load_clicked(self) -> None:
        text = self.recipe_path.text().strip()
        if not text:
            self._set_status("Recipe path must not be empty", error=True)
            return
        self.load_recipe_file(text)

    def _save_clicked(self) -> None:
        text = self.recipe_path.text().strip()
        if not text:
            self._set_status("Recipe path must not be empty", error=True)
            return
        self.save_recipe_file(text)

    def _browse_load(self) -> None:
        selected, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Load recipe JSON",
            self.recipe_path.text().strip() or str(Path.cwd()),
            "JSON files (*.json);;All files (*.*)",
        )
        if selected:
            self.recipe_path.setText(selected)
            self.load_recipe_file(selected)

    def _run(self) -> None:
        if self._closed or self._running or self.recipe is None or not self._connected:
            return
        sequencer = RecipeSequencer(BackendRecipeTarget(self.backend))
        self._sequencer = sequencer
        self._running = True
        self.last_result = None
        for row in range(self.steps_table.rowCount()):
            self._set_row_status(row, "Pending")
        self._update_controls()
        self._set_status("Running recipe…")
        progress = self._progress
        recipe = self.recipe

        def operation() -> RecipeResult:
            return sequencer.run(
                recipe,
                on_step_start=lambda index, step: progress.step_started.emit(index, step),
                on_step_finish=lambda result: progress.step_finished.emit(result),
            )

        def success(result: object) -> None:
            self._recipe_finished(result)

        def failure(error: BaseException) -> None:
            self._recipe_failed(error)

        try:
            self.runner.submit(operation, on_success=success, on_error=failure)
        except Exception as exc:  # noqa: BLE001 - runner may already be shut down.
            self._running = False
            self._set_status(f"Recipe could not start: {exc}", error=True)
            self._update_controls()

    def _pause(self) -> None:
        if self._sequencer is not None and self._running:
            self._sequencer.pause()
            self._set_status("Recipe paused")

    def _resume(self) -> None:
        if self._sequencer is not None and self._running:
            self._sequencer.resume()
            self._set_status("Recipe running…")

    def _cancel(self) -> None:
        if self._sequencer is not None and self._running:
            self._sequencer.cancel()
            self._set_status("Cancelling recipe…", error=True)

    def _on_step_started(self, index: int, step: object) -> None:
        if self._closed:
            return
        self._set_row_status(index, "Running")
        name = getattr(step, "name", "")
        self._set_status(f"Step {index + 1}: {name}")

    def _on_step_finished(self, result: object) -> None:
        if self._closed:
            return
        index = getattr(result, "index", -1)
        skipped = bool(getattr(result, "skipped", False))
        attempts = int(getattr(result, "attempts", 1))
        text = (
            "Skipped" if skipped else ("Done" if attempts == 1 else f"Done ({attempts} attempts)")
        )
        self._set_row_status(int(index), text)

    def _recipe_finished(self, result: object) -> None:
        self._running = False
        self._sequencer = None
        if not isinstance(result, RecipeResult):
            self._set_status("Recipe returned an invalid result", error=True)
            self._update_controls()
            return
        self.last_result = result
        self.recipe_finished.emit(result, self.recipe)
        if result.state is RecipeRunState.COMPLETED:
            message = f"Recipe completed in {result.duration_s:.3f}s"
        elif result.state is RecipeRunState.CANCELLED:
            message = "Recipe cancelled"
        else:
            message = f"Recipe failed: {result.error or 'unknown error'}"
        self._set_status(message, error=result.state is RecipeRunState.FAILED)
        self._update_controls()

    def _recipe_failed(self, error: BaseException) -> None:
        self._running = False
        self._sequencer = None
        self._set_status(f"Recipe failed: {error}", error=True)
        self._update_controls()

    def _update_controls(self) -> None:
        editable = not self._running and not self._closed
        self.load_button.setEnabled(editable)
        self.browse_load_button.setEnabled(editable)
        self.save_button.setEnabled(editable and self.recipe is not None)
        self.recipe_path.setEnabled(editable)
        self.steps_table.setEnabled(True)
        self.run_button.setEnabled(editable and self._connected and self.recipe is not None)
        self.pause_button.setEnabled(self._running)
        self.resume_button.setEnabled(self._running)
        self.cancel_button.setEnabled(self._running)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


__all__ = ["RecipePage"]
