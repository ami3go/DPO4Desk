"""Multi-channel live waveform plot widget."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget

_CHANNEL_COLORS = {
    "CH1": "#facc15",
    "CH2": "#22d3ee",
    "CH3": "#f472b6",
    "CH4": "#4ade80",
}


class LiveWaveformPlot(QWidget):
    """Draw up to four decimated waveform series on one time axis."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(460, 280)
        self.setObjectName("liveWaveformPlot")
        self._series: list[tuple[str, tuple[float, ...], tuple[float, ...]]] = []
        self._x_unit = ""
        self._y_unit = ""

    def sizeHint(self) -> QSize:
        return QSize(700, 400)

    @property
    def has_waveform(self) -> bool:
        return bool(self._series)

    def set_series(
        self,
        series: Sequence[tuple[str, Sequence[float], Sequence[float]]],
        *,
        x_unit: str = "",
        y_unit: str = "",
    ) -> None:
        self._series = [
            (
                str(source),
                tuple(float(value) for value in x_values),
                tuple(float(value) for value in y_values),
            )
            for source, x_values, y_values in series
            if x_values and y_values
        ]
        self._x_unit = x_unit
        self._y_unit = y_unit
        self.update()

    def clear(self) -> None:
        self._series.clear()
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
        grid_color.setAlpha(55)
        painter.fillRect(self.rect(), background)

        left, right, top, bottom = 64.0, 16.0, 34.0, 42.0
        plot = QRectF(
            left,
            top,
            max(1.0, self.width() - left - right),
            max(1.0, self.height() - top - bottom),
        )
        if not self._series:
            painter.setPen(text_color)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No live waveform")
            painter.end()
            return

        xs = [x for _source, x_values, _y_values in self._series for x in x_values]
        ys = [y for _source, _x_values, y_values in self._series for y in y_values]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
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

        painter.setPen(QPen(grid_color, 1.0, Qt.PenStyle.DotLine))
        for index in range(1, 5):
            y_position = plot.top() + plot.height() * index / 5.0
            painter.drawLine(QPointF(plot.left(), y_position), QPointF(plot.right(), y_position))
        for index in range(1, 9):
            x_position = plot.left() + plot.width() * index / 9.0
            painter.drawLine(QPointF(x_position, plot.top()), QPointF(x_position, plot.bottom()))

        painter.setPen(QPen(text_color, 1.0))
        painter.drawRect(plot)

        for position, (source, x_values, y_values) in enumerate(self._series):
            color = QColor(
                _CHANNEL_COLORS.get(
                    source.upper(),
                    palette.color(QPalette.ColorRole.Highlight).name(),
                )
            )
            path = QPainterPath()
            path.moveTo(QPointF(map_x(x_values[0]), map_y(y_values[0])))
            for x_value, y_value in zip(x_values[1:], y_values[1:], strict=False):
                path.lineTo(QPointF(map_x(x_value), map_y(y_value)))
            painter.setPen(QPen(color, 1.5))
            painter.drawPath(path)
            painter.setPen(color)
            painter.drawText(
                QRectF(
                    plot.left() + 8.0 + position * 64.0,
                    top - 30.0,
                    60.0,
                    20.0,
                ),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                source,
            )

        label_font = QFont(self.font())
        label_font.setPointSize(max(8, label_font.pointSize() - 1))
        painter.setFont(label_font)
        painter.setPen(text_color)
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
            QRectF(plot.left(), plot.bottom() + 4.0, 100.0, bottom - 4.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            _format_value(x_min),
        )
        painter.drawText(
            QRectF(plot.right() - 100.0, plot.bottom() + 4.0, 100.0, bottom - 4.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            _format_value(x_max),
        )
        painter.drawText(
            QRectF(plot.left(), plot.bottom() + 4.0, plot.width(), bottom - 4.0),
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignTop,
            f"X: {self._x_unit or 's'} · Y: {self._y_unit or 'V'}",
        )
        painter.end()


def _format_value(value: float) -> str:
    magnitude = abs(value)
    if magnitude and (magnitude >= 1.0e4 or magnitude < 1.0e-2):
        return f"{value:.3e}"
    return f"{value:.4g}"


__all__ = ["LiveWaveformPlot"]
