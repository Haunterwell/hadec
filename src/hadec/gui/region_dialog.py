"""Marcar a área do killfeed e testar a leitura."""

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QRadioButton, QSlider, QVBoxLayout,
                               QWidget)

from ..feed import classify, group_lines
from ..frames import cut_out, grab_frame
from ..i18n import notice, tr
from ..matches import CLOCK, CODE, MatchArea, read_mark
from ..models import Region, VideoInfo
from . import style
from .widgets import TimeSpin, fit, plain, to_pixmap
from .worker import Jobs

SUGGESTION = Region(0, 0.17, 0.25, 0.25)
MATCH_SUGGESTION = Region(0.46, 0.005, 0.08, 0.04)  # relógio no topo, ao centro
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
        unit = None
        if self._from is not None:
            unit = QRectF(self._from, self._to).normalized()
        elif self._region:
            unit = QRectF(self._region.x, self._region.y, self._region.w, self._region.h)
        if unit is not None:
            area = QRectF(frame.x() + unit.x() * frame.width(),
                          frame.y() + unit.y() * frame.height(),
                          unit.width() * frame.width(), unit.height() * frame.height())
            painter.setPen(QPen(QColor(style.ACCENT), 2))
            painter.setBrush(QColor(style.ACCENT_SOFT))
            painter.drawRect(area)


class RegionDialog(QDialog):
    def __init__(self, info: VideoInfo, region: Region | None, names: list[str], tolerance: float,
                 ignored: list[str], reader_factory, time: float | None = None, parent=None,
                 match: MatchArea | None = None, for_match: bool = False):
        super().__init__(parent)
        self._for_match = for_match
        self._selected_match: MatchArea | None = None
        self._info, self._names, self._tolerance = info, names, tolerance
        self._ignored, self._reader_factory = ignored, reader_factory
        self._jobs = Jobs(self)
        self._selected: Region | None = None
        self._request = 0  # quadro pedido
        self._test_request = 0
        self._frame_ready = False
        last = max(0.0, info.duration - 0.5)

        title = tr("match.title" if for_match else "region.title")
        self.setWindowTitle(title)
        self.view = RegionView()
        if for_match:
            self.view.set_region(match.region if match else MATCH_SUGGESTION)
        else:
            self.view.set_region(region or SUGGESTION)
        self.view.setAccessibleName(title)
        self.clock_option = QRadioButton(tr("match.clock"))
        self.code_option = QRadioButton(tr("match.code"))
        (self.code_option if match and match.kind == CODE else self.clock_option).setChecked(True)
        self.time = TimeSpin(last)
        self.time.setAccessibleName(tr("region.time"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, int(last))
        self.slider.setAccessibleName(tr("region.time"))
        self.status = plain()
        self.status.setWordWrap(True)
        self.crop = QLabel()
        self.crop.setMinimumSize(280, 130)
        self.crop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.texts = plain()
        self.texts.setWordWrap(True)
        self.lines = QListWidget()
        self.lines.setAccessibleName(tr("region.lines"))
        self.lines.setWordWrap(True)
        self.test_button = QPushButton(tr("region.test"))
        self.test_button.setEnabled(False)

        buttons = QDialogButtonBox()
        ok = buttons.addButton(tr("region.use"), QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setProperty("primary", True)
        ok.setAutoDefault(False)
        self.test_button.setAutoDefault(False)
        buttons.addButton(tr("common.cancel"), QDialogButtonBox.ButtonRole.RejectRole)

        hint = QLabel(tr("match.hint" if for_match else "region.hint"))
        hint.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("region.time")))
        row.addWidget(self.slider, 1)
        row.addWidget(self.time)
        left = QVBoxLayout()
        if for_match:
            for option, text in ((self.clock_option, "match.clock_hint"),
                                 (self.code_option, "match.code_hint")):
                explain = plain()
                explain.setText(tr(text))
                explain.setWordWrap(True)
                left.addWidget(option)
                left.addWidget(explain)
            self.clock_option.toggled.connect(self._area_changed)
        left.addWidget(hint)
        left.addWidget(self.view, 1)
        left.addLayout(row)
        right = QVBoxLayout()
        right.addWidget(self.test_button)
        right.addWidget(self.crop)
        right.addWidget(QLabel(tr("region.read")))
        right.addWidget(self.texts)
        lines_label = QLabel(tr("region.lines"))
        right.addWidget(lines_label)
        right.addWidget(self.lines, 1)
        if for_match:
            lines_label.hide()
            self.lines.hide()
            right.addStretch(1)
        right.addWidget(self.status)
        both = QHBoxLayout()
        both.addLayout(left, 3)
        both.addLayout(right, 1)
        page = QVBoxLayout(self)
        page.addLayout(both, 1)
        page.addWidget(buttons)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._load)
        self.slider.valueChanged.connect(self.time.setValue)
        self.time.valueChanged.connect(self._time_changed)
        self.view.changed.connect(self._area_changed)
        self.test_button.clicked.connect(self._test)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        fit(self, 1180, 640)
        self.time.setValue(min(last, info.duration / 2 if time is None else time))
        self._timer.stop()
        self._load()

    def selected(self) -> Region | None:
        return self._selected

    def selected_match(self) -> MatchArea | None:
        return self._selected_match

    def kind(self) -> str:
        return CLOCK if self.clock_option.isChecked() else CODE

    def current_time(self) -> float:
        return self.time.value()

    def accept(self) -> None:
        self._selected = self.view.region()
        if self._for_match:
            self._selected_match = MatchArea(self.kind(), self._selected)
        super().accept()

    def done(self, code: int) -> None:
        self._timer.stop()
        self._jobs.abandon()
        super().done(code)

    # --- quadro ---

    def _time_changed(self, value: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(int(value))
        self.slider.blockSignals(False)
        # até o quadro novo chegar, o da tela não vale para o teste
        self._request += 1
        self._test_request += 1
        self._frame_ready = False
        self.test_button.setEnabled(False)
        self._timer.start()

    def _load(self) -> None:
        self._request += 1
        self._test_request += 1
        self._frame_ready = False
        request, time, info = self._request, self.time.value(), self._info
        self.test_button.setEnabled(False)
        self._clear()
        self.status.setText(tr("region.loading"))

        def loaded(image) -> None:
            if request == self._request:
                self.view.set_image(image)
                self._frame_ready = True
                self.status.clear()
                self.test_button.setEnabled(True)

        def failed(n) -> None:
            if request == self._request:
                self.status.setText(notice(n))

        self._jobs.start(lambda progress, cancelled: grab_frame(info, time), loaded, failed)

    def _area_changed(self) -> None:
        self._test_request += 1  # um teste em andamento era da área antiga
        self._clear()
        self.test_button.setEnabled(self._frame_ready)
        if not self._frame_ready:
            self.status.setText(tr("region.loading"))

    def _clear(self) -> None:
        self.lines.clear()
        self.texts.clear()
        self.crop.clear()
        self.status.clear()

    # --- testar ---

    def _test(self) -> None:
        self._test_request += 1
        request = self._test_request
        self._clear()
        image = cut_out(self.view.image(), self.view.region(), self._info)
        self.crop.setPixmap(to_pixmap(image).scaled(
            self.crop.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
        self.test_button.setEnabled(False)
        self.status.setText(tr("region.reading"))
        make = self._reader_factory

        def read(boxes) -> None:
            if request != self._test_request:
                return
            self.test_button.setEnabled(True)
            self.texts.setText(" | ".join(b.text for b in boxes))
            if self._for_match:
                mark = read_mark(boxes, self.kind())
                missing = "region.no_clock" if self.kind() == CLOCK else "region.no_code"
                self.status.setText(tr(missing) if mark is None else _mark_text(mark))
                return
            kinds = {"kill": tr("region.kill"), "death": tr("region.death"),
                     "objective": tr("region.objective"), "other": tr("region.other")}
            for line in group_lines(boxes):
                kind = classify(line, self._names, self._tolerance, self._ignored)
                item = QListWidgetItem(f"{line.killer} → {line.target}: {kinds[kind]}")
                if kind == "kill":
                    item.setForeground(QColor(style.GOOD))
                self.lines.addItem(item)
            self.status.setText("" if self.lines.count() else tr("region.nothing"))

        def failed(n) -> None:
            if request == self._test_request:
                self.test_button.setEnabled(True)
                self.status.setText(notice(n))

        self._jobs.start(lambda progress, cancelled: make().read(image), read, failed)


def _mark_text(mark) -> str:
    if isinstance(mark, str):
        return tr("match.read", value=mark)
    hours, rest = divmod(mark, 3600)
    clock = f"{hours}:{rest // 60:02}:{rest % 60:02}" if hours else f"{rest // 60}:{rest % 60:02}"
    return tr("match.read", value=clock)
