"""Quadro do vídeo com as áreas desenhadas por cima."""

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSizePolicy, QSlider, QStackedWidget,
                               QVBoxLayout, QWidget)

from ..feed import classify, classify_player, group_lines
from ..frames import cut_out, grab_frame
from ..i18n import notice, tr
from ..matches import CLOCK, CODE, MatchArea, read_mark
from ..models import Region, VideoInfo
from . import style
from .widgets import TimeSpin, clock, plain, to_pixmap

MINIMUM = 0.02
SUGGESTION = Region(0, 0.17, 0.25, 0.25)
MATCH_SUGGESTION = Region(0.46, 0.005, 0.08, 0.04)  # relógio no topo, ao centro


_KINDS = {"kill": "region.kill", "death": "region.death", "objective": "region.objective",
          "other": "region.other"}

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
        self._dashed = False
        self._passive_dashed = False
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

    def set_dashed(self, active: bool, passive: bool = False) -> None:
        """Tracejado = só uma sugestão, ainda não marcada."""
        self._dashed, self._passive_dashed = active, passive
        self.update()

    def dashed(self) -> bool:
        return self._dashed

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
            self._dashed = False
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
                       color or style.GOOD, label, self._passive_dashed)
        unit = None
        if self._from is not None:
            unit = QRectF(self._from, self._to).normalized()
        elif self._region:
            unit = QRectF(self._region.x, self._region.y, self._region.w, self._region.h)
        if unit is not None:
            self._draw(painter, frame, unit, self._color, self._label,
                       self._dashed and self._from is None)

    def _draw(self, painter: QPainter, frame: QRectF, unit: QRectF, color: str, label: str,
              dashed: bool = False) -> None:
        area = QRectF(frame.x() + unit.x() * frame.width(),
                      frame.y() + unit.y() * frame.height(),
                      unit.width() * frame.width(), unit.height() * frame.height())
        line = QColor(color)
        fill = QColor(color)
        fill.setAlpha(0x18 if dashed else 0x30)
        pen = QPen(line, 2)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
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


class PreviewPanel(QWidget):
    """Prévia de trabalho: quadro da VOD, barra de tempo, áreas e Testar."""

    region_changed = Signal(object)
    match_changed = Signal(object)
    choose_video = Signal()

    def __init__(self, reader_factory: Callable, parent=None):
        super().__init__(parent)
        from .worker import Jobs
        self._reader_factory = reader_factory
        self._jobs = Jobs(self)
        self._info: VideoInfo | None = None
        self._region: Region | None = None
        self._match: MatchArea | None = None
        self._split = False
        self._names: list[str] = []
        self._players: list[list[str]] | None = None
        self._tolerance = 80.0
        self._ignored: list[str] = []
        self._request = 0  # quadro pedido
        self._test_request = 0
        self._frame_ready = False

        # sem vídeo
        self.empty_label = QLabel(tr("preview.empty"))
        self.empty_label.setObjectName("title")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose_button = QPushButton(tr("common.choose"))
        self.choose_button.setProperty("primary", True)
        self.choose_button.clicked.connect(self.choose_video)
        empty = QWidget()
        empty.setObjectName("drop")
        box = QVBoxLayout(empty)
        box.addStretch(1)
        box.addWidget(self.empty_label)
        box.addWidget(self.choose_button, 0, Qt.AlignmentFlag.AlignHCenter)
        box.addStretch(1)

        # com vídeo
        self.video_label = plain()
        self.video_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.change_button = QPushButton(tr("preview.change"))
        self.change_button.clicked.connect(self.choose_video)
        self.view = RegionView()
        self.view.setMinimumSize(320, 180)
        self.view.setToolTip(tr("preview.hint"))
        self.time = TimeSpin(0)
        self.time.setAccessibleName(tr("region.time"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName(tr("region.time"))
        self.adjust_label = QLabel(tr("preview.adjust"))
        self.killfeed_option = QPushButton(tr("preview.killfeed"))
        self.clock_option = QPushButton(tr("preview.clock"))
        self._options = QButtonGroup(self)
        for option in (self.killfeed_option, self.clock_option):
            option.setCheckable(True)
            option.setProperty("segment", True)
            option.setAutoDefault(False)
            self._options.addButton(option)
        self.killfeed_option.setChecked(True)
        self.match_kind = QComboBox()
        self.match_kind.addItem(tr("match.clock"), CLOCK)
        self.match_kind.addItem(tr("match.code"), CODE)
        self.match_kind.setToolTip(tr("match.code_hint"))
        self.match_kind.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.test_button = QPushButton(tr("region.test"))
        self.test_button.setAutoDefault(False)
        self.test_button.setEnabled(False)
        self.use_button = QPushButton(tr("preview.use"))
        self.use_button.setAutoDefault(False)
        self.use_button.setToolTip(tr("preview.use_hint"))
        self.status = plain()
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lines = QListWidget()
        self.lines.setAccessibleName(tr("region.lines"))
        self.lines.setMaximumHeight(96)

        head = QHBoxLayout()
        head.addWidget(self.video_label, 1)
        head.addWidget(self.change_button)
        bar = QHBoxLayout()
        bar.addWidget(self.slider, 1)
        bar.addWidget(self.time)
        adjust = QHBoxLayout()
        adjust.setSpacing(6)
        adjust.addWidget(self.adjust_label)
        adjust.addWidget(self.killfeed_option)
        adjust.addWidget(self.clock_option)
        adjust.addWidget(self.match_kind)
        adjust.addSpacing(6)
        adjust.addWidget(self.test_button)
        adjust.addWidget(self.use_button)
        adjust.addWidget(self.status, 1)
        work = QWidget()
        page = QVBoxLayout(work)
        page.setContentsMargins(0, 0, 0, 0)
        page.addLayout(head)
        page.addWidget(self.view, 1)
        page.addLayout(bar)
        page.addLayout(adjust)
        page.addWidget(self.lines)

        self._pages = QStackedWidget()
        self._pages.addWidget(empty)
        self._pages.addWidget(work)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._pages)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._load)
        self.slider.valueChanged.connect(self.time.setValue)
        self.time.valueChanged.connect(self._time_changed)
        self.view.changed.connect(self._dragged)
        self._options.buttonClicked.connect(lambda _: self._mode_changed())
        self.match_kind.currentIndexChanged.connect(self._kind_changed)
        self.test_button.clicked.connect(self._test)
        self.use_button.clicked.connect(lambda: self._adopt(self.view.region()))
        self._refresh()

    # --- entrada ---

    def set_video(self, info: VideoInfo | None, time: float | None = None) -> None:
        self._info = info
        self._request += 1
        self._test_request += 1
        self._frame_ready = False
        self._timer.stop()
        self.test_button.setEnabled(False)
        self._clear()
        if info is None:
            self.view.clear_image()
            self._pages.setCurrentIndex(0)
            return
        self._pages.setCurrentIndex(1)
        self.view.clear_image()
        self.video_label.setText(f"{info.path.name} · {info.width}×{info.height} · "
                                 f"{info.fps:g} fps · {clock(info.duration)}")
        self.video_label.setToolTip(str(info.path))
        last = max(0.0, info.duration - 0.5)
        for w in (self.time, self.slider):
            w.blockSignals(True)
        self.time.setMaximum(last)
        self.slider.setRange(0, int(last))
        self.time.setValue(min(last, info.duration / 2 if time is None else time))
        self.slider.setValue(int(self.time.value()))
        for w in (self.time, self.slider):
            w.blockSignals(False)
        self._load()

    def set_areas(self, region: Region | None, match: MatchArea | None, split: bool) -> None:
        if (region, match, split) != (self._region, self._match, self._split):
            self._forget_test()
        self._region, self._match, self._split = region, match, split
        if not split:
            self.killfeed_option.setChecked(True)
        if match is not None:
            self.match_kind.blockSignals(True)
            self.match_kind.setCurrentIndex(self.match_kind.findData(match.kind))
            self.match_kind.blockSignals(False)
        self._refresh()

    def set_reading(self, names: list[str], tolerance: float, ignored: list[str],
                    players: list[list[str]] | None = None) -> None:
        self._names, self._tolerance, self._ignored = list(names), tolerance, list(ignored)
        self._players = [list(p) for p in players] if players else None

    def _describe(self, line) -> tuple[str, str]:
        """Como a linha é entendida, e o texto que a descreve no Testar."""
        if self._players is None:
            found = classify(line, self._names, self._tolerance, self._ignored)
            return found, tr(_KINDS[found])
        found, who = classify_player(line, self._players, self._tolerance, self._ignored)
        if who is None:
            return found, tr(_KINDS[found])
        key = "region.kill_of" if found == "kill" else "region.death_of"
        return found, tr(key, player=self._players[who][0])

    def current_time(self) -> float:
        return self.time.value()

    def abandon(self) -> None:
        """Para o carregamento e descarta resultados pendentes (ao fechar a janela)."""
        self._timer.stop()
        self._jobs.abandon()

    # --- estado ---

    def _clock_mode(self) -> bool:
        return self._split and self.clock_option.isChecked()

    def _kind(self) -> str:
        return self.match_kind.currentData()

    def _refresh(self) -> None:
        for w in (self.adjust_label, self.killfeed_option, self.clock_option):
            w.setVisible(self._split)
        on_clock = self._clock_mode()
        self.match_kind.setVisible(on_clock)
        self._show_lines()
        killfeed = (self._region or SUGGESTION, style.ACCENT, tr("preview.killfeed"),
                    self._region is None)
        match_region = self._match.region if self._match else None
        clock_area = (match_region or MATCH_SUGGESTION, style.GOOD, tr("preview.clock"),
                      match_region is None)
        active, other = (clock_area, killfeed) if on_clock else (killfeed, clock_area)
        self.view.set_region(active[0])
        self.view.set_active_style(active[1], active[2])
        if self._split:
            self.view.set_passive(other[0], other[1], other[2])
        else:
            self.view.set_passive(None)
        self.view.set_dashed(active[3], self._split and other[3])
        self.use_button.setVisible(active[3])

    def _mode_changed(self) -> None:
        self._forget_test()
        self._refresh()

    def _dragged(self) -> None:
        self._adopt(self.view.region())

    def _adopt(self, region: Region | None) -> None:
        """A área desenhada, ou a sugestão aceita, passa a valer."""
        self._forget_test()
        if region is None:
            return
        if self._clock_mode():
            self._match = MatchArea(self._kind(), region)
            self._refresh()
            self.match_changed.emit(self._match)
        else:
            self._region = region
            self._refresh()
            self.region_changed.emit(region)

    def _kind_changed(self) -> None:
        self._forget_test()
        if self._match is not None:
            self._match = MatchArea(self._kind(), self._match.region)
            self.match_changed.emit(self._match)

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
        if self._info is None:
            return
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
                self.test_button.setEnabled(True)
                self._idle_status()

        def failed(n) -> None:
            if request == self._request:
                self.status.setText(notice(n))

        self._jobs.start(lambda progress, cancelled: grab_frame(info, time), loaded, failed)

    def _forget_test(self) -> None:
        self._test_request += 1  # um teste em andamento era da área antiga
        self._clear()
        self.test_button.setEnabled(self._frame_ready)
        if self._info is not None and not self._frame_ready:
            self.status.setText(tr("region.loading"))
        else:
            self._idle_status()

    def _idle_status(self) -> None:
        """Enquanto a área é só uma sugestão, diz como marcar."""
        self.status.setText(tr("preview.hint") if self.view.dashed() else "")

    def _clear(self) -> None:
        self.lines.clear()
        self.status.clear()
        self.status.setToolTip("")
        self._show_lines()

    def _show_lines(self) -> None:
        """A lista só ocupa espaço quando há linhas lidas do killfeed."""
        self.lines.setVisible(not self._clock_mode() and self.lines.count() > 0)

    # --- testar ---

    def _test(self) -> None:
        if not self._frame_ready or self.view.region() is None:
            return
        self._test_request += 1
        request = self._test_request
        self._clear()
        image = cut_out(self.view.image(), self.view.region(), self._info)
        self.test_button.setEnabled(False)
        self.status.setText(tr("region.reading"))
        make, on_clock, kind = self._reader_factory, self._clock_mode(), self._kind()

        def read(boxes) -> None:
            if request != self._test_request:
                return
            self.test_button.setEnabled(True)
            raw = " | ".join(b.text for b in boxes)
            self.status.setToolTip(raw)
            seen = "\n" + tr("preview.raw", text=raw) if raw else ""
            if on_clock:
                mark = read_mark(boxes, kind)
                missing = "region.no_clock" if kind == CLOCK else "region.no_code"
                self.status.setText(tr(missing) + seen if mark is None else mark_text(mark))
                return
            for line in group_lines(boxes):
                found, text = self._describe(line)
                item = QListWidgetItem(f"{line.killer} → {line.target}: {text}")
                if found == "kill":
                    item.setForeground(QColor(style.GOOD))
                self.lines.addItem(item)
            self._show_lines()
            self.status.setText("" if self.lines.count() else tr("region.nothing") + seen)

        def failed(n) -> None:
            if request == self._test_request:
                self.test_button.setEnabled(True)
                self.status.setText(notice(n))

        self._jobs.start(lambda progress, cancelled: make().read(image), read, failed)


def mark_text(mark) -> str:
    if isinstance(mark, str):
        return tr("match.read", value=mark)
    hours, rest = divmod(mark, 3600)
    value = f"{hours}:{rest // 60:02}:{rest % 60:02}" if hours else f"{rest // 60}:{rest % 60:02}"
    return tr("match.read", value=value)
