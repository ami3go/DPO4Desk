"""Application message log page for the DPO4Desk shell."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LogPage(QWidget):
    """Read-only rolling log of status messages emitted by application pages."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        controls = QHBoxLayout()
        label = QLabel("Application messages")
        controls.addWidget(label)
        controls.addStretch(1)
        self.clear_button = QPushButton("Clear")
        self.clear_button.clicked.connect(self.clear)
        controls.addWidget(self.clear_button)
        layout.addLayout(controls)

        self.log = QPlainTextEdit()
        self.log.setObjectName("applicationLog")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5_000)
        layout.addWidget(self.log, 1)

    def append(self, message: str) -> None:
        text = str(message).strip()
        if not text:
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.appendPlainText(f"[{stamp}] {text}")

    def clear(self) -> None:
        self.log.clear()

    def text(self) -> str:
        return self.log.toPlainText()


__all__ = ["LogPage"]
