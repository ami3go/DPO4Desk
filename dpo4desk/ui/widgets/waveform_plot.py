"""Small Qt waveform plot widget for GUI-owned display data."""

from __future__ import annotations

import math
from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget


class WaveformPlot(QWidget):
    """Draw a bounded sequence of (time, voltage) display points.

    Decimation and scaling are deliberately done before the data reaches this
    widget. The plot performs no instrument I/O and has no backend dependency.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(420, 260)
        self.setObjectName("waveformPlot")
        self._points: list[tuple[float, float]] = []
        self._x_unit = ""
        self._y_unit = ""

    def sizeHint(self) -> QSize:
        return QSize(640, 360)

    @property
    def point_count(self) -> int:
        return len(self._points)

    @property
    def has_waveform(self) -> bool:
        return bool(self._points)

    def set_waveform(
        self,
        points: Sequence[tuple[float, float]],
        *,
        x_unit: str,
        y_unit: str,
    ) -> None:
        self._points = [
            (float(x_value), float(y_value))
            for x_value, y_value in points
            if math.isfinite(float(x_value)) and math.isfinite(float(y_value))
        ]
        self._x_unit = x_unit
        self._y_unit = y_unit
        self.update()

    def clear_waveform(self) -> None:
        self._points.clear()
        self._x_unit = ""
        self._y_unit = ""
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        palette = self.palette()
        background = palette.color(QPalette.ColorRole.Base)
        text_color = palette.color(QPalette.ColorRole.Text)
        grid_color = QColor(text_color)
        grid_color.setAlpha(60)
        painter.fillRect(self.rect(), background)

        left, right, top, bottom = 64.0, 16.0, 18.0, 42.0
        plot = QRectF(
            left,
            top,
            max(1.0, self.width() - left - right),
            max(1.0, self.height() - top - bottom),
        )
        if not self._points:
            painter.setPen(text_color)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "No waveform loaded",
            )
            painter.end()
            return

        x_values = [point[0] for point in self._points]
        y_values = [point[1] for point in self._points]
        x_min, x_max = min(x_values), max(x_values)
        y_min, y_max = min(y_values), max(y_values)
        if x_min == x_max:
            x_min -= 0.5
            x_max += 0.5
        if y_min == y_max:
            y_min -= 1.0
            y_max += 1.0

        def map_x(value: float) -> float:
            return plot.left() + (value - x_min) / (x_max - x_min) * plot.width()

        def map_y(value: float) -> float:
            return plot.bottom() - (value - y_min) / (y_max - y_min) * plot.height()

        grid_pen = QPen(grid_color, 1.0, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        for index in range(1, 5):
            y_position = plot.top() + plot.height() * index / 5.0
            painter.drawLine(QPointF(plot.left(), y_position), QPointF(plot.right(), y_position))
        for index in range(1, 9):
            x_position = plot.left() + plot.width() * index / 9.0
            painter.drawLine(QPointF(x_position, plot.top()), QPointF(x_position, plot.bottom()))

        border_pen = QPen(text_color, 1.0)
        painter.setPen(border_pen)
        painter.drawRect(plot)

        path = QPainterPath()
        path.moveTo(QPointF(map_x(self._points[0][0]), map_y(self._points[0][1])))
        for x_value, y_value in self._points[1:]:
            path.lineTo(QPointF(map_x(x_value), map_y(y_value)))
        trace_color = palette.color(QPalette.ColorRole.Highlight)
        painter.setPen(QPen(trace_color, 1.5))
        painter.drawPath(path)

        label_font = QFont(self.font())
        label_font.setPointSize(max(8, label_font.pointSize() - 1))
        painter.setFont(label_font)
        painter.setPen(text_color)
        painter.drawText(
            QRectF(plot.left(), 0.0, plot.width(), top - 2.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
            f"Y: {self._y_unit}" if self._y_unit else "Y",
        )
        painter.drawText(
            QRectF(plot.left(), plot.bottom() + 4.0, plot.width(), bottom - 4.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            f"X: {self._x_unit}" if self._x_unit else "X",
        )
        painter.drawText(
            QRectF(0.0, plot.top(), left - 6.0, 20.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            _format_value(y_max),
        )
        painter.drawText(
            QRectF(0.0, plot.bottom() - 20.0, left - 6.0, 20.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
            _format_value(y_min),
        )
        painter.drawText(
            QRectF(plot.left(), plot.bottom() + 4.0, 80.0, bottom - 4.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            _format_value(x_min),
        )
        painter.drawText(
            QRectF(plot.right() - 80.0, plot.bottom() + 4.0, 80.0, bottom - 4.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            _format_value(x_max),
        )
        painter.end()


def _format_value(value: float) -> str:
    magnitude = abs(value)
    if magnitude and (magnitude >= 1.0e4 or magnitude < 1.0e-2):
        return f"{value:.3e}"
    return f"{value:.4g}"


__all__ = ["WaveformPlot"]
