"""Tela principal."""

import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog,
                               QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QProgressBar, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from .. import settings as store
from ..analyze import Options, Result, analyze
from ..i18n import notice, set_language, summary_text, tr
from ..media import MediaError, probe
from ..models import Notice, Region
from ..session import Item, Session
from ..settings import Profile, Settings
from . import dialogs
from .dialogs import TITLE
from .region_dialog import RegionDialog
from .result_dialog import ExportDialog, ResultDialog, no_kills_text
from .review import ReviewWindow
from .settings_dialog import SettingsDialog
from .widgets import (CalmCombo, CalmSpin, TimeSpin, choose, clock, combo, decode_options,
                      mode_options, seconds_spin)
from .worker import Jobs, Worker


def remaining(elapsed: float, p: float) -> float | None:
    """Segundos que faltam; nos primeiros 3% a conta ainda não é confiável."""
    return elapsed * (1 - p) / p if p > 0.03 else None


def _new_reader():
    from ..ocr import Reader  # carregar o OCR leva segundos: só quando for usado
    return Reader()


class SharedReader:
    """Cria o leitor uma única vez, na linha de quem pedir primeiro."""

    def __init__(self, factory: Callable):
        self._factory, self._reader, self._lock = factory, None, threading.Lock()

    def __call__(self):
        with self._lock:
            if self._reader is None:
                self._reader = self._factory()
            return self._reader


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings, settings_path: Path, reader_factory: Callable = _new_reader,
                 analyze: Callable = analyze):
        super().__init__()
        self.settings_path = Path(settings_path)
        self.session = Session(settings)
        self.jobs = Jobs(self)
        self.reader = SharedReader(reader_factory)
        self._analyze = analyze
        self._worker: Worker | None = None
        self._started = 0.0
        self._closing = False
        self._loading = False
        self._test_time: float | None = None
        last = next((p for p in settings.profiles if p.name == settings.last_profile), None)
        if last:
            self.session.apply_profile(last)
        else:
            self.session.settings = replace(settings, last_profile=None)
        self.setWindowTitle(TITLE)
        self.setAcceptDrops(True)
        self.resize(820, 800)
        self.build()

    # --- montagem ---

    def build(self) -> None:
        """Monta a janela no idioma atual, a partir da sessão."""
        set_language(self.session.settings.language)
        self._menus()
        self.form = QWidget()
        form = QVBoxLayout(self.form)
        form.setContentsMargins(0, 0, 0, 0)
        for group in (self._video_group(), self._player_group(), self._cut_group(),
                      self._output_group()):
            form.addWidget(group)
        form.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.form)

        self.problems = QLabel()
        self.problems.setObjectName("problems")
        self.problems.setWordWrap(True)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_button = QPushButton(tr("main.cut"))
        self.result_button.clicked.connect(lambda: self.show_result())
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setAccessibleName(tr("main.progress"))
        self.eta = QLabel()
        self.analyze_button = QPushButton(tr("main.analyze"))
        self.analyze_button.setProperty("primary", True)
        self.analyze_button.clicked.connect(self.start_analysis)
        self.cancel_button = QPushButton(tr("common.cancel"))
        self.cancel_button.clicked.connect(self.cancel)

        result = QHBoxLayout()
        result.addWidget(self.result_label, 1)
        result.addWidget(self.result_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.progress, 1)
        bottom.addWidget(self.eta)
        bottom.addWidget(self.problems, 1)
        bottom.addWidget(self.cancel_button)
        bottom.addWidget(self.analyze_button)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(scroll, 1)
        layout.addLayout(result)
        layout.addLayout(bottom)
        self.setCentralWidget(page)
        self.load()

    def _menus(self) -> None:
        bar = self.menuBar()
        bar.clear()
        menu = bar.addMenu(tr("menu.file"))
        self.open_action = QAction(tr("menu.open_video"), self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.triggered.connect(self.choose_video)
        self.analysis_action = QAction(tr("menu.open_analysis"), self)
        self.analysis_action.triggered.connect(self.choose_analysis)
        self.quit_action = QAction(tr("menu.quit"), self)
        self.quit_action.triggered.connect(self.close)
        menu.addAction(self.open_action)
        menu.addAction(self.analysis_action)
        menu.addSeparator()
        menu.addAction(self.quit_action)
        self.settings_action = QAction(tr("menu.open_settings"), self)
        self.settings_action.triggered.connect(self.open_settings)
        bar.addMenu(tr("menu.settings")).addAction(self.settings_action)

    def _button(self, text: str, action: Callable) -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(action)
        return button

    def _path_row(self, name: str, action: Callable) -> tuple[QLineEdit, QHBoxLayout]:
        field = QLineEdit()
        field.setReadOnly(True)
        field.setAccessibleName(name)
        row = QHBoxLayout()
        row.addWidget(field, 1)
        row.addWidget(self._button(tr("common.choose"), action))
        return field, row

    def _video_group(self) -> QGroupBox:
        group = QGroupBox(tr("main.video"))
        self.video, row = self._path_row(tr("main.video"), self.choose_video)
        self.video.setPlaceholderText(tr("main.drop_here"))
        self.video_info = QLabel()
        self.video_info.setProperty("muted", True)
        self.start, self.end = TimeSpin(), TimeSpin()
        self.start.setAccessibleName(tr("main.start"))
        self.end.setAccessibleName(tr("main.end"))
        span = QHBoxLayout()
        span.addWidget(QLabel(tr("main.start")))
        span.addWidget(self.start)
        span.addWidget(QLabel(tr("main.end")))
        span.addWidget(self.end)
        span.addStretch(1)
        span.addWidget(self.video_info)
        layout = QVBoxLayout(group)
        layout.addLayout(row)
        layout.addLayout(span)
        self.start.valueChanged.connect(self._changed)
        self.end.valueChanged.connect(self._changed)
        return group

    def _player_group(self) -> QGroupBox:
        group = QGroupBox(tr("main.player"))
        self.profile = CalmCombo()
        self.profile.setAccessibleName(tr("main.profile"))
        self.profile.currentIndexChanged.connect(self._profile_chosen)
        profile = QHBoxLayout()
        profile.addWidget(self.profile, 1)
        profile.addWidget(self._button(tr("main.save_profile"), self.save_profile))
        self.nickname, self.aliases = QLineEdit(), QLineEdit()
        self.aliases.setPlaceholderText(tr("main.aliases_hint"))
        self.tolerance = CalmSpin()
        self.tolerance.setRange(50, 100)
        self.tolerance.setDecimals(0)
        self.tolerance.setAccessibleName(tr("main.tolerance"))
        self.tolerance.setToolTip(tr("main.tolerance_hint"))
        self.region_label = QLabel()
        self.region_button = self._button(tr("main.region_button"), self.edit_region)
        region = QHBoxLayout()
        region.addWidget(self.region_label, 1)
        region.addWidget(self.region_button)
        form = QFormLayout(group)
        form.addRow(tr("main.profile"), profile)
        form.addRow(tr("main.nickname"), self.nickname)
        form.addRow(tr("main.aliases"), self.aliases)
        tolerance = QHBoxLayout()
        tolerance.addWidget(self.tolerance)
        tolerance.addStretch(1)
        form.addRow(tr("main.tolerance"), tolerance)
        form.addRow(tr("main.region"), region)
        self.nickname.textChanged.connect(self._changed)
        self.aliases.textChanged.connect(self._changed)
        self.tolerance.valueChanged.connect(self._changed)
        return group

    def _cut_group(self) -> QGroupBox:
        group = QGroupBox(tr("main.cuts"))
        self.before, self.after = seconds_spin(), seconds_spin()
        self.before.setAccessibleName(tr("main.before"))
        self.after.setAccessibleName(tr("main.after"))
        self.merge = QCheckBox(tr("main.merge"))
        self.mode = combo(mode_options(), tr("main.mode"))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("main.before")))
        row.addWidget(self.before)
        row.addSpacing(12)
        row.addWidget(QLabel(tr("main.after")))
        row.addWidget(self.after)
        row.addStretch(1)
        kind = QHBoxLayout()
        kind.addWidget(QLabel(tr("main.mode")))
        kind.addWidget(self.mode)
        kind.addSpacing(12)
        kind.addWidget(self.merge)
        kind.addStretch(1)
        layout = QVBoxLayout(group)
        layout.addLayout(row)
        layout.addLayout(kind)
        self.before.valueChanged.connect(self._seconds_changed)
        self.after.valueChanged.connect(self._seconds_changed)
        self.merge.toggled.connect(self._changed)
        self.mode.currentIndexChanged.connect(self._changed)
        return group

    def _output_group(self) -> QGroupBox:
        group = QGroupBox(tr("main.output_group"))
        self.output, row = self._path_row(tr("main.output"), self.choose_output)
        self.decode = combo(decode_options(), tr("main.decode"))
        decode = QHBoxLayout()
        decode.addWidget(self.decode)
        decode.addStretch(1)
        form = QFormLayout(group)
        form.addRow(tr("main.output"), row)
        form.addRow(tr("main.decode"), decode)
        self.decode.currentIndexChanged.connect(self._changed)
        return group

    # --- sessão para a tela ---

    def load(self) -> None:
        s, settings = self.session, self.session.settings
        self._loading = True
        try:
            for spin in (self.start, self.end):
                spin.setMaximum(s.video.duration if s.video else 0.0)
            self.start.setValue(s.start)
            self.end.setValue(s.end)
            self.video.setText(str(s.video.path) if s.video else "")
            self.video_info.setText(
                f"{s.video.width}x{s.video.height}  {s.video.fps:g} fps  {clock(s.video.duration)}"
                if s.video else "")
            self.profile.clear()
            self.profile.addItem(tr("main.no_profile"), None)
            for p in settings.profiles:
                self.profile.addItem(p.name, p.name)
            choose(self.profile, settings.last_profile)
            self.nickname.setText(s.nickname)
            self.aliases.setText(", ".join(s.aliases))
            self.tolerance.setValue(s.tolerance)
            self.before.setValue(s.before)
            self.after.setValue(s.after)
            self.merge.setChecked(settings.merge)
            choose(self.mode, settings.mode)
            choose(self.decode, settings.decode)
            self.output.setText(str(settings.output) if settings.output else "")
        finally:
            self._loading = False
        self.refresh()

    def refresh(self) -> None:
        s, running = self.session, self.running()
        problems = [] if running else s.problems()
        self.problems.setText("\n".join(tr(f"problem.{p}") for p in problems))
        self.problems.setVisible(not running)
        self.form.setEnabled(not running)
        self.menuBar().setEnabled(not running)
        self.analyze_button.setEnabled(not problems and not running)
        self.analyze_button.setVisible(not running)
        for w in (self.progress, self.eta, self.cancel_button):
            w.setVisible(running)
        r = s.region
        self.region_label.setText(
            tr("main.region_set", x=f"{r.x:.0%}", y=f"{r.y:.0%}", w=f"{r.w:.0%}", h=f"{r.h:.0%}")
            if r else tr("main.region_missing"))
        self.region_button.setEnabled(not s.video_missing())
        has_result = s.result is not None and not running
        self.result_label.setVisible(has_result)
        self.result_button.setVisible(has_result)
        if has_result:
            self.result_label.setText(summary_text(
                s.player, [i.kill for i in s.items], s.clip_count("all"), s.result.completed))

    # --- tela para a sessão ---

    def _changed(self, *_) -> None:
        if self._loading:
            return
        s = self.session
        s.start, s.end = self.start.value(), self.end.value()
        s.nickname = self.nickname.text()
        s.aliases = [a.strip() for a in self.aliases.text().split(",") if a.strip()]
        s.tolerance = self.tolerance.value()
        s.settings = replace(s.settings, merge=self.merge.isChecked(),
                             mode=self.mode.currentData(), decode=self.decode.currentData())
        self.refresh()

    def _seconds_changed(self, *_) -> None:
        if self._loading:
            return
        s = self.session
        s.set_seconds(self.before.value(), self.after.value())
        # com um perfil escolhido, os segundos são do perfil
        if s.settings.last_profile is None:
            s.settings = replace(s.settings, before=s.before, after=s.after)
        self.refresh()

    # --- vídeo, área e pasta ---

    def choose_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu.open_video"), "",
                                              f"{tr('main.videos')} (*.mp4);;* (*)")
        if path:
            self.open_video(Path(path))

    def open_video(self, path: Path) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            info = probe(path)
        except MediaError as e:
            error = e.notice()
        else:
            error = None
        finally:
            QApplication.restoreOverrideCursor()
        if error:
            self.show_error(notice(error))
            return
        self.session.set_video(info)
        self._test_time = None
        self.load()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() and not self.running():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        files = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if files and not self.running():
            event.acceptProposedAction()
            self.open_video(Path(files[0]))

    def edit_region(self) -> None:
        s = self.session
        options = s.options()
        dialog = RegionDialog(s.video, s.region, options.names, s.tolerance, options.ignored,
                              self.reader, self._test_time, self)
        if dialog.exec():
            self.set_region(dialog.selected())
        self._test_time = dialog.current_time()

    def set_region(self, region: Region | None) -> None:
        self.session.region = region
        self.refresh()

    def choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("main.output"), self.output.text())
        if folder:
            self.set_output(Path(folder))

    def set_output(self, folder: Path) -> None:
        self.session.settings = replace(self.session.settings, output=Path(folder))
        self.load()
        self.save_settings()

    # --- configurações ---

    def open_settings(self) -> None:
        old = self.session.settings
        dialog = SettingsDialog(old, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        s, new = self.session, dialog.value()
        s.settings = new
        # com um perfil escolhido, valem os valores do perfil
        if new.last_profile is None:
            if (new.before, new.after) != (old.before, old.after):
                s.set_seconds(new.before, new.after)
            if new.tolerance != old.tolerance:
                s.tolerance = new.tolerance
        self.save_settings()
        self.build()

    # --- análise anterior ---

    def choose_analysis(self) -> None:
        folder = store.data_folder() / "analises"
        path, _ = QFileDialog.getOpenFileName(self, tr("menu.open_analysis"), str(folder),
                                              f"{tr('main.analysis_files')} (*.json)")
        if path:
            self.open_analysis(Path(path))

    def open_analysis(self, path: Path) -> None:
        settings = replace(self.session.settings, last_profile=None)
        try:
            self.session = Session.open(path, settings)
        except MediaError as e:
            self.show_error(notice(e.notice()))
            return
        self._test_time = None
        self.ensure_video()
        self.load()
        if self.session.result.kills and not self.session.video_missing():
            self.show_result()

    def ensure_video(self) -> bool:
        """Se a VOD mudou de lugar, pergunta onde ela está, sem perder as kills."""
        while self.session.video_missing():
            path = self.ask_video()
            if path is None:
                return False
            try:
                self.session.relocate(probe(path))
            except MediaError as e:
                self.show_error(notice(e.notice()))
            else:
                self.keep_session()
        return True

    def ask_video(self) -> Path | None:
        path, _ = QFileDialog.getOpenFileName(self, tr("main.find_video"), "",
                                              f"{tr('main.videos')} (*.mp4);;* (*)")
        return Path(path) if path else None

    # --- perfis ---

    def _profile_chosen(self, *_) -> None:
        if self._loading:
            return
        name = self.profile.currentData()
        self.session.settings = replace(self.session.settings, last_profile=name)
        found = next((p for p in self.session.settings.profiles if p.name == name), None)
        if found:
            self.session.apply_profile(found)
        self.load()

    def save_profile(self) -> None:
        name = self.ask_text(tr("main.save_profile"), tr("main.profile_name"),
                             self.profile.currentData() or self.nickname.text().strip())
        name = (name or "").strip()
        if not name:
            return
        settings = self.session.settings
        new: Profile = self.session.to_profile(name)
        exists = any(p.name == name for p in settings.profiles)
        if exists and not self.ask(tr("main.replace_profile", name=name)):
            return
        profiles = ([new if p.name == name else p for p in settings.profiles] if exists
                    else [*settings.profiles, new])
        self.session.settings = replace(settings, profiles=profiles, last_profile=name)
        self.load()
        self.save_settings()

    # --- análise ---

    def running(self) -> bool:
        return self._worker is not None

    def start_analysis(self) -> None:
        self.refresh()
        if not self.running() and not self.session.problems():
            self._run(self.session.options())

    def _run(self, options: Options) -> None:
        info, reader, job = self.session.video, self.reader, self._analyze
        self._started = time.monotonic()
        self.progress.setValue(0)
        self.eta.setText(tr("main.starting"))
        self.cancel_button.setEnabled(True)
        self._worker = self.jobs.start(
            lambda progress, cancelled: job(info, options, reader(), progress, cancelled),
            lambda result: self._analyzed(result, options),
            lambda n: self._analysis_failed(n, options), self._progressed)
        self.refresh()

    def cancel(self) -> None:
        if self._worker:
            self._worker.cancel()
            self.cancel_button.setEnabled(False)
            self.eta.setText(tr("main.cancelling"))

    def _progressed(self, p: float) -> None:
        self.progress.setValue(round(p * 1000))
        if not self.cancel_button.isEnabled():
            return
        left = remaining(time.monotonic() - self._started, p)
        if left is not None:
            self.eta.setText(tr("main.remaining", time=clock(round(left))))

    def _analyzed(self, result: Result, options: Options) -> None:
        self._worker = None
        self.session.set_result(result, options)
        self.keep_session()
        self.refresh()
        if self._closing:
            self.close()
        else:
            self.show_result()

    def _analysis_failed(self, n: Notice, options: Options) -> None:
        self._worker = None
        self.refresh()
        if self._closing:
            self.close()
        elif n.code == "gpu_failed":
            if self.ask(tr("main.gpu_ask")):
                self._run(replace(options, decode="cpu"))
        else:
            self.show_error(notice(n))

    def keep_session(self) -> None:
        try:
            self.session.save()
        except OSError as e:
            self.show_error(tr("main.not_saved", detail=str(e)))

    def show_result(self) -> None:
        if not self.session.items:
            self.show_info(no_kills_text(self.session.result))
            return
        choice = self.ask_cut()
        if choice == "review":
            self.review()
        elif choice != "later":
            self.run_export(self.session.select(choice))

    def ask_cut(self) -> str:
        dialog = ResultDialog(self.session, self)
        dialog.exec()
        return dialog.choice

    def review(self) -> None:
        if self.ensure_video():
            ReviewWindow(self.session, self.run_export, None, self).exec()
            self.keep_session()
            self.load()

    def run_export(self, items: list[Item]) -> None:
        if not self.ensure_video():
            return
        dialog = ExportDialog(self.session, items, self)
        if dialog.start():
            dialog.exec()
        self.load()
        self.save_settings()

    # --- mensagens (trocadas nos testes) ---

    def show_error(self, text: str) -> None:
        dialogs.show_error(self, text)

    def show_info(self, text: str) -> None:
        dialogs.show_info(self, text)

    def ask(self, text: str) -> bool:
        return dialogs.ask(self, text)

    def ask_text(self, title: str, label: str, text: str) -> str | None:
        return dialogs.ask_text(self, title, label, text)

    # --- fim ---

    def save_settings(self) -> None:
        try:
            store.save(self.settings_path, self.session.settings)
        except OSError as e:
            self.show_error(tr("main.not_saved", detail=str(e)))

    def closeEvent(self, event) -> None:
        if self.running():
            event.ignore()
            if not self._closing and self.ask(tr("main.close_running")):
                # a análise pode ter acabado enquanto a pergunta estava na tela
                self._closing = True
                if self.running():
                    self.cancel()
                else:
                    self.close()
            return
        self.save_settings()
        self.jobs.stop()
        event.accept()
