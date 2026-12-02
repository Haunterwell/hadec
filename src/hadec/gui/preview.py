"""Quadro do vídeo com as áreas desenhadas por cima."""

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..models import Region
from . import style
from .widgets import to_pixmap

MINIMUM = 0.02


class RegionView(QWidget):
    """Mostra um quadro do vídeo e deixa arrastar um retângulo sobre ele."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image: np.ndarray | None = None
        self._pixmap = None
        self._region: Region | None = None
        self._from: QPointF | None = None
        self._to: QPointF | None = None
        self._color = style.ACCENT
        self._label = ""
        self._passive: tuple[Region | None, str, str] = (None, "", "")
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMinimumSize(320, 180)

    def sizeHint(self) -> QSize:
        return QSize(800, 450)

    def has_image(self) -> bool:
        return self._image is not None

    def image(self) -> np.ndarray | None:
        return self._image

    def set_image(self, image: np.ndarray) -> None:
        self._image = image
        self._pixmap = to_pixmap(image)
        self.update()

    def clear_image(self) -> None:
        self._image = None
        self._pixmap = None
        self._from = self._to = None
        self.update()

    def set_active_style(self, color: str, label: str) -> None:
        """Cor e etiqueta do retângulo que o arrasto edita."""
        self._color, self._label = color, label
        self.update()

    def set_passive(self, region: Region | None, color: str = "", label: str = "") -> None:
        """Outro retângulo, só desenhado."""
        self._passive = (region, color, label)
        self.update()

    def passive(self) -> tuple[Region | None, str, str]:
        return self._passive

    def region(self) -> Region | None:
        return self._region

    def set_region(self, region: Region | None) -> None:
        self._region = region
        self.update()

    def _frame(self) -> QRectF:
        """Onde a imagem aparece, descontadas as faixas."""
        h, w = self._image.shape[:2]
        k = min(self.width() / w, self.height() / h)
        return QRectF((self.width() - w * k) / 2, (self.height() - h * k) / 2, w * k, h * k)

    def _unit(self, p: QPointF) -> QPointF:
        f = self._frame()
        return QPointF(min(max((p.x() - f.x()) / f.width(), 0.0), 1.0),
                       min(max((p.y() - f.y()) / f.height(), 0.0), 1.0))

    def mousePressEvent(self, event) -> None:
        if self._image is not None and event.button() == Qt.MouseButton.LeftButton:
            self._from = self._to = self._unit(event.position())

    def mouseMoveEvent(self, event) -> None:
        if self._from is not None:
            self._to = self._unit(event.position())
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._from is None or event.button() != Qt.MouseButton.LeftButton:
            return
        r = QRectF(self._from, self._unit(event.position())).normalized()
        self._from = self._to = None
        if r.width() >= MINIMUM and r.height() >= MINIMUM:
            self._region = Region(r.x(), r.y(), r.width(), r.height())
            self.changed.emit()
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(style.DEEP))
        if self._pixmap is None:
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        frame = self._frame()
        painter.drawPixmap(frame, self._pixmap, QRectF(self._pixmap.rect()))
        passive, color, label = self._passive
        if passive is not None:
            self._draw(painter, frame, QRectF(passive.x, passive.y, passive.w, passive.h),
                       color or style.GOOD, label)
        unit = None
        if self._from is not None:
            unit = QRectF(self._from, self._to).normalized()
        elif self._region:
            unit = QRectF(self._region.x, self._region.y, self._region.w, self._region.h)
        if unit is not None:
            self._draw(painter, frame, unit, self._color, self._label)

    def _draw(self, painter: QPainter, frame: QRectF, unit: QRectF, color: str, label: str) -> None:
        area = QRectF(frame.x() + unit.x() * frame.width(),
                      frame.y() + unit.y() * frame.height(),
                      unit.width() * frame.width(), unit.height() * frame.height())
        line = QColor(color)
        fill = QColor(color)
        fill.setAlpha(0x30)
        painter.setPen(QPen(line, 2))
        painter.setBrush(fill)
        painter.drawRect(area)
        if not label:
            return
        metrics = painter.fontMetrics()
        tag = QRectF(0, 0, metrics.horizontalAdvance(label) + 12, metrics.height() + 4)
        tag.moveTopLeft(QPointF(area.left(), area.bottom() + 3))
        if tag.bottom() > frame.bottom():  # sem espaço embaixo: põe acima
            tag.moveBottomLeft(QPointF(area.left(), area.top() - 3))
        if tag.right() > frame.right():
            tag.moveRight(frame.right())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(line)
        painter.drawRoundedRect(tag, 4, 4)
        painter.setPen(QColor(style.ON_ACCENT))
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, label)
