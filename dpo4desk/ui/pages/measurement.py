"""Measurement slot management page for the DPO4Desk shell."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...backend import (
    MeasurementConfiguration,
    MeasurementReading,
    MeasurementSetup,
    ScopeBackend,
)
from ..workers import BackendTaskRunner

MEASUREMENT_TYPES = (
    "AMPLITUDE",
    "MAXIMUM",
    "MINIMUM",
    "MEAN",
    "PK2PK",
    "RMS",
    "CRMS",
    "HIGH",
    "LOW",
    "OVERSHOOT",
    "UNDERSHOOT",
    "FREQUENCY",
    "PERIOD",
    "RISE",
    "FALL",
    "PWIDTH",
    "NWIDTH",
    "PDUTY",
    "NDUTY",
    "DELAY",
    "PHASE",
    "AREA",
    "CAREA",
    "CYCLES",
    "PULSES",
    "EDGES",
)
MEASUREMENT_SOURCES = ("CH1", "CH2", "CH3", "CH4", "MATH", "REF1", "REF2", "REF3", "REF4")
MEASUREMENT_TABLE_HEADERS = ("Slot", "State", "Type", "Source 1", "Source 2", "Value")


class MeasurementPage(QWidget):
    """Manage MEAS1..MEAS8 slots through the backend contract."""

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
        self._setups: dict[int, MeasurementSetup] = {}
        self._build_ui()
        self._reset_table()
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._busy

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        table_group = QGroupBox("Existing measurements")
        table_layout = QVBoxLayout(table_group)
        self.table = QTableWidget(8, len(MEASUREMENT_TABLE_HEADERS))
        self.table.setObjectName("measurementTable")
        self.table.setHorizontalHeaderLabels(list(MEASUREMENT_TABLE_HEADERS))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(210)
        self.table.itemSelectionChanged.connect(self._table_selection_changed)
        table_layout.addWidget(self.table)
        table_buttons = QHBoxLayout()
        self.read_all_button = QPushButton("Read all")
        self.read_all_button.clicked.connect(self._read_all)
        table_buttons.addWidget(self.read_all_button)
        self.read_slot_button = QPushButton("Read selected slot")
        self.read_slot_button.clicked.connect(self._read_slot)
        table_buttons.addWidget(self.read_slot_button)
        self.read_value_button = QPushButton("Read value")
        self.read_value_button.clicked.connect(self._read_value)
        table_buttons.addWidget(self.read_value_button)
        table_buttons.addStretch(1)
        table_layout.addLayout(table_buttons)
        layout.addWidget(table_group)

        editor_group = QGroupBox("Measurement editor")
        editor_form = QFormLayout(editor_group)
        self.slot = QSpinBox()
        self.slot.setRange(1, 8)
        self.slot.setValue(1)
        editor_form.addRow("Slot", self.slot)
        self.measurement_type = QComboBox()
        self.measurement_type.setEditable(True)
        self.measurement_type.addItems(MEASUREMENT_TYPES)
        editor_form.addRow("Measurement type", self.measurement_type)
        self.source1 = QComboBox()
        self.source1.setEditable(True)
        self.source1.addItems(MEASUREMENT_SOURCES)
        editor_form.addRow("Source 1", self.source1)
        self.source2 = QComboBox()
        self.source2.setEditable(True)
        self.source2.addItems(("", *MEASUREMENT_SOURCES))
        editor_form.addRow("Source 2 (optional)", self.source2)

        editor_buttons = QHBoxLayout()
        self.apply_button = QPushButton("Apply measurement")
        self.apply_button.clicked.connect(self._apply)
        editor_buttons.addWidget(self.apply_button)
        self.disable_button = QPushButton("Disable slot")
        self.disable_button.clicked.connect(self._disable_slot)
        editor_buttons.addWidget(self.disable_button)
        self.disable_all_button = QPushButton("Disable all")
        self.disable_all_button.clicked.connect(self._disable_all)
        editor_buttons.addWidget(self.disable_all_button)
        editor_buttons.addStretch(1)
        editor_form.addRow(editor_buttons)
        layout.addWidget(editor_group)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("measurementStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

    def set_connected(self, connected: bool) -> None:
        was_connected = self._connected
        self._connected = bool(connected)
        if not self._connected:
            self._setups.clear()
            self._reset_table()
        elif not was_connected:
            self._set_status("Connected; read measurements to load slot state.")
        self._update_controls()

    def shutdown(self) -> None:
        self._closed = True

    def _reset_table(self) -> None:
        for row in range(8):
            self._set_cell(row, 0, str(row + 1))
            for column in range(1, len(MEASUREMENT_TABLE_HEADERS)):
                self._set_cell(row, column, "")

    def _set_cell(self, row: int, column: int, text: str) -> None:
        item = self.table.item(row, column)
        if item is None:
            self.table.setItem(row, column, QTableWidgetItem(text))
        else:
            item.setText(text)

    def _table_selection_changed(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        slot = rows[0].row() + 1
        self.slot.setValue(slot)
        setup = self._setups.get(slot)
        if setup is not None:
            self._populate_editor(setup)

    def _populate_editor(self, setup: MeasurementSetup) -> None:
        self.slot.setValue(setup.slot)
        _set_combo_text(self.measurement_type, setup.measurement_type)
        _set_combo_text(self.source1, setup.source1)
        _set_combo_text(self.source2, setup.source2 or "")

    def _read_all(self) -> None:
        self._submit(
            self.backend.get_all_measurement_setups,
            self._setups_loaded,
            "Reading MEAS1..MEAS8…",
        )

    def _setups_loaded(self, result: object) -> None:
        setups = tuple(result)  # type: ignore[arg-type]
        self._setups = {int(setup.slot): setup for setup in setups}
        for slot in range(1, 9):
            setup = self._setups.get(slot)
            if setup is None:
                continue
            self._update_row(setup)
        self._set_status(f"Loaded {len(self._setups)} measurement slot(s)")

    def _read_slot(self) -> None:
        slot = self.slot.value()
        self._submit(
            lambda: self.backend.get_measurement_setup(slot),
            self._slot_loaded,
            f"Reading MEAS{slot}…",
        )

    def _slot_loaded(self, result: object) -> None:
        setup: MeasurementSetup = result  # type: ignore[assignment]
        self._setups[setup.slot] = setup
        self._update_row(setup)
        self._populate_editor(setup)
        self._set_status(f"Loaded MEAS{setup.slot}")

    def _read_value(self) -> None:
        slot = self.slot.value()
        self._submit(
            lambda: self.backend.read_measurement(slot),
            self._reading_loaded,
            f"Reading MEAS{slot} value…",
        )

    def _reading_loaded(self, result: object) -> None:
        reading: MeasurementReading = result  # type: ignore[assignment]
        row = reading.slot - 1
        self._set_cell(row, 5, reading.raw_value)
        setup = self._setups.get(reading.slot)
        if setup is not None:
            self._setups[reading.slot] = replace(setup, value=reading.raw_value)
        value_text = reading.raw_value or "no value"
        self._set_status(f"MEAS{reading.slot} = {value_text}")

    def _apply(self) -> None:
        measurement_type = self.measurement_type.currentText().strip()
        source1 = self.source1.currentText().strip()
        if not measurement_type:
            self._set_status("Measurement type must not be empty", error=True)
            return
        if not source1:
            self._set_status("Measurement source must not be empty", error=True)
            return
        configuration = MeasurementConfiguration(
            slot=self.slot.value(),
            measurement_type=measurement_type,
            source1=source1,
            source2=self.source2.currentText().strip() or None,
        )

        def operation() -> MeasurementSetup:
            self.backend.configure_measurement(configuration)
            return self.backend.get_measurement_setup(configuration.slot)

        self._submit(
            operation,
            self._slot_loaded,
            f"Applying MEAS{configuration.slot}…",
        )

    def _disable_slot(self) -> None:
        slot = self.slot.value()

        def operation() -> MeasurementSetup:
            self.backend.disable_measurement(slot)
            return self.backend.get_measurement_setup(slot)

        self._submit(operation, self._slot_loaded, f"Disabling MEAS{slot}…")

    def _disable_all(self) -> None:
        def operation() -> tuple[MeasurementSetup, ...]:
            self.backend.disable_all_measurements()
            return self.backend.get_all_measurement_setups()

        self._submit(operation, self._setups_loaded, "Disabling all measurements…")

    def _update_row(self, setup: MeasurementSetup) -> None:
        row = setup.slot - 1
        self._set_cell(row, 0, str(setup.slot))
        self._set_cell(row, 1, "ON" if setup.enabled else "OFF")
        self._set_cell(row, 2, setup.measurement_type)
        self._set_cell(row, 3, setup.source1)
        self._set_cell(row, 4, setup.source2 or "")
        self._set_cell(row, 5, setup.value or "")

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
            self.read_all_button,
            self.read_slot_button,
            self.read_value_button,
            self.apply_button,
            self.disable_button,
            self.disable_all_button,
        ):
            button.setEnabled(enabled)
        for widget in (
            self.table,
            self.slot,
            self.measurement_type,
            self.source1,
            self.source2,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_label.setText(message)
        self.status_label.setStyleSheet("color: #b91c1c;" if error else "")
        self.status_message.emit(message)


def _set_combo_text(combo: QComboBox, text: str) -> None:
    combo.setCurrentText(text)


__all__ = ["MeasurementPage"]
