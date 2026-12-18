"""Qt trend plot widget for already-decimated measurement snapshots."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...workflows.trend import (
    DEFAULT_RENDER_POINTS,
    MeasurementTrendModel,
    TrendSnapshot,
)


class TrendPlotWidget(QWidget):
    """Lightweight painter for multi-series measurement snapshots."""

    def __init__(self, model: MeasurementTrendModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("measurementTrendPlot")
        self._model = model
        self._render_points = DEFAULT_RENDER_POINTS
        self._window_s: float | None = None
        self._frozen: tuple[TrendSnapshot, ...] | None = None
        self._units: dict[str, str] = {}
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_render_points(self, count: int) -> None:
        self._render_points = max(2, int(count))
        self.update()

    def set_window(self, seconds: float | None) -> None:
        self._window_s = seconds
        self.update()

    def set_units(self, units: dict[str, str]) -> None:
        self._units = dict(units)
        self.update()

    def set_model(self, model: MeasurementTrendModel) -> None:
        self._model = model
        if self._frozen is not None:
            self._frozen = ()
        self.update()

    def set_frozen(self, frozen: bool) -> None:
        self._frozen = self._current_snapshots() if frozen else None
        self.update()

    @property
    def is_frozen(self) -> bool:
        return self._frozen is not None

    def _current_snapshots(self) -> tuple[TrendSnapshot, ...]:
        return tuple(
            snapshot
            for snapshot in self._model.snapshots(
                max_points=self._render_points,
                window_s=self._window_s,
            )
            if snapshot.samples
        )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bounds = QRectF(self.rect()).adjusted(50.0, 15.0, -15.0, -35.0)
        palette = self.palette()
        painter.fillRect(self.rect(), palette.base())
        painter.setPen(QPen(palette.mid().color(), 1.0))
        painter.drawRect(bounds)

        snapshots = self._frozen if self._frozen is not None else self._current_snapshots()
        if not snapshots:
            painter.setPen(palette.text().color())
            painter.drawText(bounds, Qt.AlignmentFlag.AlignCenter, "No trend samples")
            return

        all_samples = [sample for snapshot in snapshots for sample in snapshot.samples]
        min_t = min(sample.timestamp_s for sample in all_samples)
        max_t = max(sample.timestamp_s for sample in all_samples)
        min_y = min(sample.value for sample in all_samples)
        max_y = max(sample.value for sample in all_samples)
        if max_t <= min_t:
            max_t = min_t + 1.0
        if max_y <= min_y:
            pad = max(1.0, abs(min_y) * 0.01)
            min_y -= pad
            max_y += pad

        painter.setPen(palette.text().color())
        painter.drawText(5, 25, f"{max_y:.6g}")
        painter.drawText(5, int(bounds.bottom()), f"{min_y:.6g}")
        painter.drawText(
            int(bounds.left()),
            int(self.height() - 8),
            f"{max_t - min_t:.3f} s window" + (" — frozen" if self._frozen is not None else ""),
        )

        legend_x = int(bounds.left())
        legend_y = 28
        for index, snapshot in enumerate(snapshots):
            color = QColor.fromHsv((index * 67) % 360, 190, 220)
            painter.setPen(QPen(color, 1.5))
            path = QPainterPath()
            for point_index, sample in enumerate(snapshot.samples):
                x_value = (
                    bounds.left() + (sample.timestamp_s - min_t) / (max_t - min_t) * bounds.width()
                )
                y_value = (
                    bounds.bottom() - (sample.value - min_y) / (max_y - min_y) * bounds.height()
                )
                point = QPointF(x_value, y_value)
                if point_index == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            painter.drawPath(path)
            unit = self._units.get(snapshot.name)
            label = f"{snapshot.name} [{unit}]" if unit else snapshot.name
            painter.drawText(legend_x, legend_y, label)
            legend_x += 80
            if legend_x > bounds.right() - 80:
                legend_x = int(bounds.left())
                legend_y += 18


__all__ = ["TrendPlotWidget"]
