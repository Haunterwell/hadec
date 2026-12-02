"""Tela de revisão: escolher, ajustar e conferir cada kill."""

from collections.abc import Callable
from html import escape
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QPushButton, QSlider, QSplitter, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..cuts import Cut
from ..export import real_start
from ..i18n import plural, tr
from ..session import Item, Session
from . import style
from .widgets import TimeSpin, card, clock, fit, seconds_spin
from .worker import Jobs

CUT, TIME, WHO, SURE, BEFORE, AFTER, REAL, PLAYER = range(8)  # Jogador aparece após Horário


class JumpSlider(QSlider):
    """Clicar na barra vai direto ao ponto clicado."""

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.width() > 1:
            p = min(max(event.position().x() / self.width(), 0.0), 1.0)
            self.setSliderPosition(round(self.minimum() + p * (self.maximum() - self.minimum())))
            self.triggerAction(QSlider.SliderAction.SliderMove)
        super().mousePressEvent(event)


class Player(QWidget):
    failed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._media = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(0.5)
        self._screen = QVideoWidget()
        self._screen.setMinimumSize(320, 180)
        self._media.setAudioOutput(self._audio)
        self._media.setVideoOutput(self._screen)
        self._pending: float | None = None
        self._ready = False
        self._duration = 0.0

        self._play = QPushButton()
        self._play.setAutoDefault(False)
        self.slider = JumpSlider(Qt.Orientation.Horizontal)
        self.slider.setSingleStep(1000)
        self.slider.setPageStep(10000)
        self.slider.setAccessibleName(tr("review.position"))
        self.time = TimeSpin()
        self.time.setAccessibleName(tr("review.position"))
        self._volume = QSlider(Qt.Orientation.Horizontal)
        self._volume.setRange(0, 100)
        self._volume.setValue(50)
        self._volume.setMaximumWidth(90)
        self._volume.setAccessibleName(tr("review.volume"))
        self._volume.setToolTip(tr("review.volume"))
        place = QHBoxLayout()
        place.addWidget(self.slider, 1)
        place.addWidget(self.time)
        row = QHBoxLayout()
        row.addWidget(self._play)
        self.steps: dict[int, QPushButton] = {}
        for seconds in (-5, -1, 1, 5):
            button = QPushButton(f"{seconds:+d} s")
            button.setAutoDefault(False)
            button.setProperty("small", True)
            button.clicked.connect(lambda _=False, n=seconds: self.seek(self.position() + n))
            self.steps[seconds] = button
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self._volume)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._screen, 1)
        layout.addLayout(place)
        layout.addLayout(row)

        self._play.clicked.connect(self.toggle)
        # só ações do usuário; a reprodução também move a barra
        self.slider.actionTriggered.connect(lambda _: self.seek(self.slider.sliderPosition() / 1000))
        self.time.valueChanged.connect(self.seek)
        self._volume.valueChanged.connect(lambda v: self._audio.setVolume(v / 100))
        self._media.positionChanged.connect(self._moved)
        self._media.mediaStatusChanged.connect(self._status)
        self._media.playbackStateChanged.connect(self._update_button)
        self._media.errorOccurred.connect(lambda *_: self.failed.emit())
        self._update_button()

    def load(self, path: Path, duration: float) -> None:
        self._ready = False
        self._duration = duration
        self.slider.setRange(0, round(duration * 1000))
        blocker = QSignalBlocker(self.time)
        self.time.setMaximum(duration)
        del blocker
        self._media.setSource(QUrl.fromLocalFile(str(path)))

    def _status(self, status) -> None:
        if status in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
            if not self._ready:
                self._ready = True
                self._media.pause()  # mostra o quadro sem tocar
                if self._pending is not None:
                    self.seek(self._pending)
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.failed.emit()

    def seek(self, seconds: float) -> None:
        seconds = min(max(0.0, seconds), self._duration)
        self._show_position(seconds)
        if self._ready:
            self._pending = None
            self._media.setPosition(round(seconds * 1000))
        else:
            self._pending = seconds

    def position(self) -> float:
        return self._media.position() / 1000 if self._ready else self._pending or 0.0

    def toggle(self) -> None:
        if self._media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._media.pause()
        else:
            self._media.play()

    def pause(self) -> None:
        self._media.pause()

    def stop(self) -> None:
        self._media.stop()
        self._media.setSource(QUrl())

    def _moved(self, ms: int) -> None:
        if self._ready:
            self._show_position(ms / 1000)

    def _show_position(self, seconds: float) -> None:
        blockers = QSignalBlocker(self.slider), QSignalBlocker(self.time)
        if not self.slider.isSliderDown():
            self.slider.setValue(round(seconds * 1000))
        if not self.time.hasFocus() or self._media.playbackState() != \
                QMediaPlayer.PlaybackState.PlayingState:
            self.time.setValue(round(seconds, 1))
        del blockers

    def _update_button(self, *_) -> None:
        playing = self._media.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self._play.setIcon(QIcon(style.icon_path("pause" if playing else "play")))
        name = tr("review.pause") if playing else tr("review.play")
        self._play.setToolTip(name)
        self._play.setAccessibleName(name)


class ReviewWindow(QDialog):
    def __init__(self, session: Session, run_export: Callable[[list[Item]], None],
                 player: QWidget | None = None, parent=None):
        super().__init__(parent)
        self.session = session
        self._run_export = run_export
        self._jobs = Jobs(self)
        self._jobs.idle.connect(self._next_real)
        self._queue: list[Item] = []
        self._real: dict[int, tuple[float, str]] = {}  # id do item: início pedido e texto
        self._filling = False
        self.setWindowTitle(tr("review.title"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        fit(self, 1340, 720)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            tr("review.cut"), tr("review.time"), tr("review.who"), tr("review.sure"),
            tr("review.before"), tr("review.after"), tr("review.real"), tr("review.player")])
        self.table.setAccessibleName(tr("review.title"))
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setTabKeyNavigation(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(WHO, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeaderItem(REAL).setToolTip(tr("review.real_hint"))
        header.moveSection(PLAYER, TIME + 1)
        self.table.setColumnHidden(PLAYER, not session.by_player())

        self.player = player or Player()
        self.notice = QLabel(tr("review.no_play"))
        self.notice.setObjectName("problems")
        self.notice.setWordWrap(True)
        self.notice.setVisible(False)
        self.total = QLabel()
        self.add_button = self._button(tr("review.add"), self._add)
        self.remove_button = self._button(tr("review.remove"), self._remove)
        self.remove_button.setEnabled(False)
        self.all_button = self._button(tr("review.mark_all"), lambda: self._mark_all(True))
        self.none_button = self._button(tr("review.mark_none"), lambda: self._mark_all(False))
        self.export_button = self._button(tr("review.export"), self._export)
        self.export_button.setProperty("primary", True)
        close = self._button(tr("common.close"), self.reject)

        right = card()
        side = right.layout()
        side.setContentsMargins(8, 8, 8, 8)
        side.addWidget(self.player, 1)
        side.addWidget(self.notice)
        side.addWidget(self.add_button)
        left = card()
        main = left.layout()
        main.setContentsMargins(8, 8, 8, 8)
        main.addWidget(self.table, 1)
        marks = QHBoxLayout()
        for b in (self.all_button, self.none_button, self.remove_button):
            marks.addWidget(b)
        marks.addStretch(1)
        main.addLayout(marks)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setChildrenCollapsible(False)
        split.setSizes([880, 460])
        bottom = QHBoxLayout()
        bottom.addWidget(self.total, 1)
        bottom.addWidget(close)
        bottom.addWidget(self.export_button)
        layout = QVBoxLayout(self)
        layout.addWidget(split, 1)
        layout.addLayout(bottom)

        self.table.itemChanged.connect(self._item_changed)
        self.table.currentCellChanged.connect(self._row_changed)
        self.player.failed.connect(lambda: self.notice.setVisible(True))
        self._fill()
        self.player.load(session.video.path, session.video.duration)
        if session.items:
            self.table.selectRow(0)

    def _button(self, text: str, action: Callable) -> QPushButton:
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(lambda: action())
        return button

    # --- tabela ---

    def _fill(self, current: Item | None = None) -> None:
        blocker = QSignalBlocker(self.table)
        items = self.session.items
        self.table.clearContents()
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            self._fill_row(row, item)
        # sem isto, a linha escolhida continuaria apontando para outra kill
        self.table.setCurrentCell(-1, -1)
        del blocker
        self._update_total()
        for item in items:
            self._want_real(item)
        if current is not None:
            blocker = QSignalBlocker(self.table)  # o player fica onde está
            self.table.selectRow(self._row(current))
            del blocker
        self.remove_button.setEnabled(bool(current and current.manual))

    def _fill_row(self, row: int, item: Item) -> None:
        mark = QTableWidgetItem()
        mark.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                      | Qt.ItemFlag.ItemIsUserCheckable)
        mark.setCheckState(Qt.CheckState.Checked if item.selected else Qt.CheckState.Unchecked)
        self.table.setItem(row, CUT, mark)
        k = item.kill
        if item.manual:
            who, sure = tr("review.manual_who"), tr("review.manual")
        else:
            who = f"{k.killer} → {k.target}"
            sure = tr("review.confirmed" if k.confirmed else "review.doubtful", score=f"{k.score:.0f}")
        self.table.setItem(row, TIME, QTableWidgetItem(clock(k.time)))
        self.table.setItem(row, PLAYER, QTableWidgetItem(k.player))
        name = QTableWidgetItem(who)
        name.setToolTip(escape(who))
        self.table.setItem(row, WHO, name)
        cell = QTableWidgetItem(sure)
        cell.setForeground(QColor(style.TEXT if item.manual else
                                  style.GOOD if k.confirmed else style.WARN))
        self.table.setItem(row, SURE, cell)
        for column, name, label in ((BEFORE, "before", "main.before"), (AFTER, "after", "main.after")):
            spin = seconds_spin(getattr(item, name))
            spin.setAccessibleName(f"{tr(label)}, {clock(k.time)}")
            spin.valueChanged.connect(
                lambda v, item=item, name=name: self._seconds_changed(item, name, v))
            self.table.setCellWidget(row, column, spin)
        known = self._real.get(id(item))
        self.table.setItem(row, REAL, QTableWidgetItem(known[1] if known else "…"))

    def _row(self, item: Item) -> int | None:
        return next((r for r, i in enumerate(self.session.items) if i is item), None)

    def _current(self) -> Item | None:
        row = self.table.currentRow()
        return self.session.items[row] if 0 <= row < len(self.session.items) else None

    def _item_changed(self, cell: QTableWidgetItem) -> None:
        if cell.column() == CUT:
            self.session.items[cell.row()].selected = cell.checkState() == Qt.CheckState.Checked
            self._update_total()

    def _row_changed(self, row: int, *_) -> None:
        item = self._current()
        self.remove_button.setEnabled(bool(item and item.manual))
        if item:
            self.player.seek(max(0.0, item.kill.time - item.before))

    def _seconds_changed(self, item: Item, name: str, value: float) -> None:
        self.session.adjust(item, name, value)
        self._update_total()
        if name == "before":
            self._want_real(item)

    def _update_total(self) -> None:
        marked = len(self.session.select("marked"))
        self.total.setText(tr("review.total", kills=plural(marked, "kill"),
                              clips=plural(self.session.clip_count("marked"), "clip")))
        self.export_button.setEnabled(marked > 0)

    # --- início real, em segundo plano ---

    def _want_real(self, item: Item) -> None:
        start = max(0.0, item.kill.time - item.before)
        known = self._real.get(id(item))
        if (known and known[0] == start) or any(q is item for q in self._queue):
            return
        self._queue.append(item)
        self._next_real()

    def _next_real(self) -> None:
        while self._queue and not self._jobs.busy():
            item = self._queue.pop(0)
            if self._row(item) is not None:
                self._start_real(item)

    def _start_real(self, item: Item) -> None:
        info, start = self.session.video, max(0.0, item.kill.time - item.before)
        cut = Cut(start, item.kill.time, (item.kill,))

        def show(text: str) -> None:
            self._real[id(item)] = (start, text)
            row = self._row(item)
            if row is not None:
                self.table.item(row, REAL).setText(text)
                self._want_real(item)  # pode ter mudado enquanto calculava

        self._jobs.start(lambda progress, cancelled: real_start(info, cut),
                         lambda t: show(clock(t)), lambda n: show("?"))

    # --- botões ---

    def _add(self) -> None:
        at, who = self.player.position(), None
        if self.session.by_player():
            who = self.ask_player([p[0] for p in self.session.analyzed.players])
            if who is None:
                return
        self._fill(self.session.add_manual(at, who))

    def ask_player(self, names: list[str]) -> str | None:
        name, ok = QInputDialog.getItem(self, tr("review.title"), tr("review.which_player"),
                                        names, 0, False)
        return name if ok and name else None

    def _remove(self) -> None:
        item = self._current()
        if item and item.manual:
            self.session.remove_manual(item)
            self._fill()

    def _mark_all(self, on: bool) -> None:
        blocker = QSignalBlocker(self.table)
        for row, item in enumerate(self.session.items):
            item.selected = on
            self.table.item(row, CUT).setCheckState(
                Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        del blocker
        self.table.viewport().update()
        self._update_total()

    def _export(self) -> None:
        self.player.pause()
        self._run_export(self.session.select("marked"))

    def done(self, code: int) -> None:
        self._queue.clear()
        self._jobs.stop()
        self.player.stop()
        try:
            self.session.save()
        except OSError:
            pass  # o resultado segue na memória; a tela principal salva de novo e avisa
        super().done(code)
