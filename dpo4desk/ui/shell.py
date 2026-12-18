"""Composition shell for the DPO4Desk desktop application."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from ..backend import ScopeBackend
from ..preferences import GuiPreferences, load_preferences
from ..preferences import save_preferences as save_gui_preferences
from .pages import (
    AcquisitionPage,
    AutomationPage,
    ChannelsPage,
    ConnectionPage,
    DisplayPage,
    EvidencePage,
    FilePage,
    LoggerPage,
    MeasurementPage,
    RecipePage,
    ScientificExportPage,
    TrendPage,
    TriggerPage,
)
from .workers import BackendTaskRunner

_PENDING_PAGES = (
    "Live View",
    "Log",
)


class MainWindow(QMainWindow):
    """Shallow QMainWindow with explicit page navigation and backend injection."""

    def __init__(
        self,
        backend: ScopeBackend,
        *,
        backend_name: str = "backend",
        preferences: GuiPreferences | None = None,
        preferences_path: str | Path | None = None,
        persist_preferences: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._apply_theme()
        self.backend = backend
        self.runner = BackendTaskRunner(self)
        self.preferences = (
            preferences if preferences is not None else load_preferences(preferences_path)
        )
        self._preferences_path = Path(preferences_path) if preferences_path is not None else None
        self._persist_preferences = persist_preferences
        self.setWindowTitle("DPO4Desk")
        self.resize(1100, 700)

        central = QWidget(self)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        self.navigation = QListWidget()
        self.navigation.setObjectName("pageNavigation")
        self.navigation.setFixedWidth(180)
        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")

        self.connection_page = ConnectionPage(self.backend, self.runner, self.preferences)
        self._add_page("Connection", self.connection_page)
        self.acquisition_page = AcquisitionPage(self.backend, self.runner)
        self._add_page("Acquisition", self.acquisition_page)
        self.channels_page = ChannelsPage(self.backend, self.runner)
        self._add_page("Channels", self.channels_page)
        self.measurement_page = MeasurementPage(self.backend, self.runner)
        self._add_page("Measurement", self.measurement_page)
        self.trigger_page = TriggerPage(self.backend, self.runner)
        self._add_page("Trigger", self.trigger_page)
        self.file_page = FilePage(self.backend, self.runner, self.preferences)
        self._add_page("File", self.file_page)
        self.display_page = DisplayPage(self.backend, self.runner)
        self._add_page("Display", self.display_page)
        self.trend_page = TrendPage(self.backend, self.runner)
        self._add_page("Trend", self.trend_page)
        self.scientific_export_page = ScientificExportPage(self.backend, self.runner)
        self._add_page("Export", self.scientific_export_page)
        self.recipe_page = RecipePage(self.backend, self.runner)
        self._add_page("Recipe", self.recipe_page)
        self.evidence_page = EvidencePage(self.backend, self.runner)
        self._add_page("Evidence", self.evidence_page)
        self.automation_page = AutomationPage(
            self.backend,
            self.runner,
            self.preferences,
        )
        self._add_page("Automation", self.automation_page)
        self.logger_page = LoggerPage(
            self.backend,
            self.runner,
            self.preferences,
        )
        self._add_page("Logger", self.logger_page)
        for title in _PENDING_PAGES:
            placeholder = QLabel(f"{title}\n\nNot yet migrated to the composed GUI.")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setObjectName(f"placeholder{title.replace(' ', '')}")
            self._add_page(title, placeholder)

        self.navigation.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.navigation.setCurrentRow(0)

        layout.addWidget(self.navigation)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.connection_page.status_message.connect(self.statusBar().showMessage)
        self.acquisition_page.status_message.connect(self.statusBar().showMessage)
        self.channels_page.status_message.connect(self.statusBar().showMessage)
        self.measurement_page.status_message.connect(self.statusBar().showMessage)
        self.trigger_page.status_message.connect(self.statusBar().showMessage)
        self.file_page.status_message.connect(self.statusBar().showMessage)
        self.display_page.status_message.connect(self.statusBar().showMessage)
        self.trend_page.status_message.connect(self.statusBar().showMessage)
        self.scientific_export_page.status_message.connect(self.statusBar().showMessage)
        self.recipe_page.status_message.connect(self.statusBar().showMessage)
        self.evidence_page.status_message.connect(self.statusBar().showMessage)
        self.automation_page.status_message.connect(self.statusBar().showMessage)
        self.logger_page.status_message.connect(self.statusBar().showMessage)
        self.recipe_page.recipe_finished.connect(self.evidence_page.set_recipe_result)
        self.connection_page.connected_changed.connect(self._on_connection_changed)
        self.connection_page.connected_changed.connect(self.acquisition_page.set_connected)
        self.connection_page.connected_changed.connect(self.channels_page.set_connected)
        self.connection_page.connected_changed.connect(self.measurement_page.set_connected)
        self.connection_page.connected_changed.connect(self.trigger_page.set_connected)
        self.connection_page.connected_changed.connect(self.file_page.set_connected)
        self.connection_page.connected_changed.connect(self.display_page.set_connected)
        self.connection_page.connected_changed.connect(self.trend_page.set_connected)
        self.connection_page.connected_changed.connect(self.scientific_export_page.set_connected)
        self.connection_page.connected_changed.connect(self.recipe_page.set_connected)
        self.connection_page.connected_changed.connect(self.evidence_page.set_connected)
        self.connection_page.connected_changed.connect(self.automation_page.set_connected)
        self.connection_page.connected_changed.connect(self.logger_page.set_connected)
        self.acquisition_page.set_connected(self.backend.connected)
        self.channels_page.set_connected(self.backend.connected)
        self.measurement_page.set_connected(self.backend.connected)
        self.trigger_page.set_connected(self.backend.connected)
        self.file_page.set_connected(self.backend.connected)
        self.display_page.set_connected(self.backend.connected)
        self.trend_page.set_connected(self.backend.connected)
        self.scientific_export_page.set_connected(self.backend.connected)
        self.recipe_page.set_connected(self.backend.connected)
        self.evidence_page.set_connected(self.backend.connected)
        self.automation_page.set_connected(self.backend.connected)
        self.logger_page.set_connected(self.backend.connected)
        self.statusBar().showMessage(f"Ready. DPO4Desk using the {backend_name} backend.")

    def _apply_theme(self) -> None:
        theme = Path(__file__).with_name("assets") / "theme.qss"
        if theme.is_file():
            self.setStyleSheet(theme.read_text(encoding="utf-8"))

    def _add_page(self, title: str, widget: QWidget) -> None:
        self.navigation.addItem(title)
        self.stack.addWidget(widget)

    def _on_connection_changed(self, connected: bool) -> None:
        if connected:
            self.statusBar().showMessage("Instrument connected.")
        else:
            self.statusBar().showMessage("Ready. DPO4Desk (disconnected).")

    def persist_preferences(self) -> Path | None:
        """Collect visible preferences and write them through the saved path."""
        self.connection_page.collect_preferences(self.preferences)
        self.file_page.collect_preferences(self.preferences)
        try:
            return save_gui_preferences(self.preferences, self._preferences_path)
        except OSError:
            return None

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._persist_preferences:
            self.persist_preferences()
        self.connection_page.shutdown()
        self.acquisition_page.shutdown()
        self.channels_page.shutdown()
        self.measurement_page.shutdown()
        self.trigger_page.shutdown()
        self.file_page.shutdown()
        self.display_page.shutdown()
        self.trend_page.shutdown()
        self.scientific_export_page.shutdown()
        self.recipe_page.shutdown()
        self.evidence_page.shutdown()
        self.automation_page.shutdown()
        self.logger_page.shutdown()
        self.runner.shutdown(2000)
        super().closeEvent(event)
