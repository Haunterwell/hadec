"""Tela principal."""

import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from .. import settings as store
from ..analyze import Options, Result, analyze
from ..i18n import notice, plural, summary_text, tr
from ..media import MediaError, probe
from ..matches import MatchArea
from ..models import Notice, Region, VideoInfo
from ..session import Item, Session, parse_players, players_text
from ..settings import Profile, Settings
from . import dialogs
from .dialogs import TITLE
from .language import apply_language
from .preview import PreviewPanel
from .result_dialog import ExportDialog, ResultDialog, no_kills_text
from .review import ReviewWindow
from .settings_dialog import SettingsDialog
from .widgets import (CalmCombo, CalmSpin, Switch, TimeSpin, card, choose, clock, combo,
                      fit, mode_options, plain, seconds_spin)
from .worker import Jobs, Worker, finish_all


def remaining(elapsed: float, p: float) -> float | None:
    """Segundos que faltam; nos primeiros 3% a conta ainda não é confiável."""
    return elapsed * (1 - p) / p if p > 0.03 else None


def _new_reader(device: str):
    from ..ocr import Reader  # carregar o OCR leva segundos: só quando for usado
    return Reader(device=device)


class SharedReader:
    """Cria um leitor para cada escolha (CPU ou GPU), na linha de quem pedir primeiro."""

    def __init__(self, factory: Callable, choice: Callable = lambda: "cpu"):
        self._factory, self._choice = factory, choice
        self._reader, self._made, self._lock = None, None, threading.Lock()

    def __call__(self):
        with self._lock:
            wanted = self._choice()
            if self._made != wanted:
                self._reader = self._factory(wanted)
                self._made = wanted
            return self._reader


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings, settings_path: Path | None, reader_factory: Callable | None = None,
                 analyze: Callable = analyze):
        super().__init__()
        self.settings_path = settings_path  # None: não gravar por cima do que não deu para ler
        self.session = Session(settings)
        self.jobs = Jobs(self)
        factory = (lambda device: reader_factory()) if reader_factory else _new_reader
        self.reader = SharedReader(factory, lambda: self.session.settings.ocr)
        self._analyze = analyze
        self._worker: Worker | None = None
        self._started = 0.0
        self._closing = False
        self._asking_close = False
        self._deferred: Callable | None = None
        self._loading = False
        self._opened = False  # os campos vieram de uma análise aberta
        self._test_time: float | None = None
        last = next((p for p in settings.profiles if p.name == settings.last_profile), None)
        if last is None:
            self.session.settings = replace(settings, last_profile=None)
        # os campos de quando a janela foi fechada valem sobre o perfil
        if settings.last or last:
            self.session.apply_profile(settings.last or last)
        self.setWindowTitle(TITLE)
        self.setAcceptDrops(True)
        fit(self, 1100, 720, centre=True)
        self.build()

    # --- montagem ---

    def build(self) -> None:
        """Monta a janela no idioma atual, a partir da sessão."""
        if getattr(self, "preview", None) is not None:
            self._test_time = self.preview.current_time() if self.preview.view.has_image() else None
            self.preview.abandon()
        apply_language(self.session.settings.language)
        self.setLocale(QLocale())
        self._menus()
        self._shown_video: object = ()  # nada mostrado ainda

        self.preview = PreviewPanel(self.reader)
        self.preview.region_changed.connect(self.set_region)
        self.preview.match_changed.connect(self.set_match_area)
        self.preview.choose_video.connect(lambda: self.choose_video())
        self.start, self.end = TimeSpin(), TimeSpin()
        self.start.setAccessibleName(tr("preview.span_from"))
        self.end.setAccessibleName(tr("preview.span_to"))
        span = QHBoxLayout()
        span.setSpacing(10)
        for text, spin in ((tr("preview.span_from"), self.start), (tr("preview.span_to"), self.end)):
            one = QVBoxLayout()
            one.setSpacing(4)
            self._labelled(one, text, spin)
            span.addLayout(one, 1)
        self.start.valueChanged.connect(self._changed)
        self.end.valueChanged.connect(self._changed)
        video = card()
        video.layout().addWidget(self.preview, 1)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.addWidget(video, 1)
        left.addLayout(span)

        column = QWidget()
        side = QVBoxLayout(column)
        side.setContentsMargins(0, 0, 6, 0)
        side.setSpacing(10)
        for block in (self._player_card(), self._cut_card(), self._output_card()):
            side.addWidget(block)
        side.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(column)
        scroll.setMinimumWidth(300)
        scroll.setMaximumWidth(380)

        self.form = QWidget()
        both = QHBoxLayout(self.form)
        both.setContentsMargins(0, 0, 0, 0)
        both.setSpacing(12)
        both.addLayout(left, 1)
        both.addWidget(scroll)

        name = QLabel("HADEC")
        name.setObjectName("title")
        self.profile = CalmCombo()
        self.profile.setAccessibleName(tr("main.profile"))
        self.profile.setMinimumWidth(160)
        self.profile.currentIndexChanged.connect(self._profile_chosen)
        self.settings_button = self._button("⚙ " + tr("menu.settings"), self.open_settings)
        self.settings_button.setAccessibleName(tr("menu.settings"))
        head = QHBoxLayout()
        head.addWidget(name)
        head.addStretch(1)
        head.addWidget(QLabel(tr("main.profile") + ":"))
        head.addWidget(self.profile)
        head.addSpacing(6)
        head.addWidget(self.settings_button)

        self.problems = plain()
        self.problems.setObjectName("problems")
        self.problems.setWordWrap(True)
        self.result_label = plain()
        self.result_label.setWordWrap(True)
        self.result_button = QPushButton(tr("main.cut"))
        self.result_button.clicked.connect(lambda: self.show_result())
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setAccessibleName(tr("main.progress"))
        self.eta = QLabel()
        self.save_profile_button = self._button(tr("main.save_profile"), self.save_profile)
        self.analyze_button = QPushButton(tr("main.analyze"))
        self.analyze_button.setProperty("primary", True)
        self.analyze_button.setMinimumWidth(120)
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
        bottom.addWidget(self.save_profile_button)
        bottom.addWidget(self.analyze_button)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(10)
        layout.addLayout(head)
        layout.addWidget(self.form, 1)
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

    def _labelled(self, layout: QVBoxLayout, text: str, field: QWidget) -> QLabel:
        label = QLabel(text)
        label.setBuddy(field)
        field.setAccessibleName(text)
        layout.addWidget(label)
        layout.addWidget(field)
        return label

    def _player_card(self) -> QFrame:
        block = card(tr("main.player"))
        layout = block.layout()
        self.nickname, self.aliases = QLineEdit(), QLineEdit()
        self.aliases.setPlaceholderText(tr("main.aliases_hint"))
        self.tolerance = CalmSpin()
        self.tolerance.setRange(50, 100)
        self.tolerance.setDecimals(0)
        self.tolerance.setToolTip(tr("main.tolerance_hint"))
        self.tolerance.setMaximumWidth(90)
        self.players = QPlainTextEdit()
        self.players.setPlaceholderText(tr("main.players_hint"))
        self.players.setToolTip(tr("main.players_hint"))
        self.players.setTabChangesFocus(True)
        self.players.setFixedHeight(self.players.fontMetrics().lineSpacing() * 5 + 16)
        # o modo normal e o Campeonato trocam estes campos de lugar
        self._single = [self.nickname, self.aliases,
                        self._labelled(layout, tr("main.nickname"), self.nickname),
                        self._labelled(layout, tr("main.aliases"), self.aliases)]
        self._many = [self.players, self._labelled(layout, tr("main.players"), self.players)]
        self._labelled(layout, tr("main.tolerance"), self.tolerance)
        self.nickname.textChanged.connect(self._changed)
        self.aliases.textChanged.connect(self._changed)
        self.players.textChanged.connect(self._changed)
        self.tolerance.valueChanged.connect(self._changed)
        return block

    def _cut_card(self) -> QFrame:
        block = card(tr("main.cuts"))
        layout = block.layout()
        self.before, self.after = seconds_spin(), seconds_spin()
        seconds = QHBoxLayout()
        for text, spin in ((tr("main.before"), self.before), (tr("main.after"), self.after)):
            one = QVBoxLayout()
            self._labelled(one, text, spin)
            seconds.addLayout(one, 1)
        layout.addLayout(seconds)
        self.mode = combo(mode_options(), tr("main.mode"))
        self._labelled(layout, tr("main.mode"), self.mode)
        self.merge = Switch(tr("main.merge"))
        self.split = Switch(tr("main.split"))
        self.whole = Switch(tr("main.whole"))
        self.championship = Switch(tr("main.championship"))
        layout.addSpacing(4)
        for switch in (self.merge, self.split, self.whole, self.championship):
            layout.addWidget(switch)
        self.championship.toggled.connect(self._changed)
        self.split.toggled.connect(self._changed)
        self.whole.toggled.connect(self._changed)
        self.before.valueChanged.connect(self._seconds_changed)
        self.after.valueChanged.connect(self._seconds_changed)
        self.merge.toggled.connect(self._changed)
        self.mode.currentIndexChanged.connect(self._changed)
        return block

    def _output_card(self) -> QFrame:
        block = card(tr("main.output"))
        self.output = QLineEdit()
        self.output.setReadOnly(True)
        self.output.setAccessibleName(tr("main.output"))
        choose_button = self._button("…", self.choose_output)
        choose_button.setProperty("small", True)
        choose_button.setAccessibleName(tr("common.choose"))
        choose_button.setToolTip(tr("common.choose"))
        row = QHBoxLayout()
        row.addWidget(self.output, 1)
        row.addWidget(choose_button)
        block.layout().addLayout(row)
        return block

    # --- sessão para a tela ---

    def load(self) -> None:
        s, settings = self.session, self.session.settings
        self._loading = True
        try:
            for spin in (self.start, self.end):
                spin.setMaximum(s.video.duration if s.video else 0.0)
            self.start.setValue(s.start)
            self.end.setValue(s.end)
            self.profile.clear()
            self.profile.addItem(tr("main.no_profile"), None)
            for p in settings.profiles:
                self.profile.addItem(p.name, p.name)
            choose(self.profile, settings.last_profile)
            self.nickname.setText(s.nickname)
            self.aliases.setText(", ".join(s.aliases))
            if parse_players(self.players.toPlainText()) != s.players:
                self.players.setPlainText(players_text(s.players))
            self.championship.setChecked(s.championship)
            self.tolerance.setValue(s.tolerance)
            self.before.setValue(s.before)
            self.after.setValue(s.after)
            self.merge.setChecked(settings.merge)
            self.split.setChecked(s.split)
            self.whole.setChecked(settings.whole_match)
            choose(self.mode, settings.mode)
            self.output.setText(str(settings.output) if settings.output else "")
        finally:
            self._loading = False
        shown = None if s.video_missing() else s.video
        if shown != self._shown_video:
            self._shown_video = shown
            self.preview.set_video(shown, self._test_time)
        self.refresh()

    def refresh(self, quick: bool = False) -> None:
        s, running = self.session, self.running()
        problems = [] if running else s.problems(quick)
        self.problems.setText("\n".join(tr(f"problem.{p}") for p in problems))
        self.problems.setVisible(not running)
        self.form.setEnabled(not running)
        self.profile.setEnabled(not running)
        self.settings_button.setEnabled(not running)
        self.save_profile_button.setEnabled(not running)
        self.menuBar().setEnabled(not running)
        self.analyze_button.setEnabled(not problems and not running)
        self.analyze_button.setVisible(not running)
        for w in (self.progress, self.eta, self.cancel_button):
            w.setVisible(running)
        self.preview.set_areas(s.region, s.match_area, s.split)
        if s.championship:
            names = [n for p in s.players for n in p]
        else:
            names = [n.strip() for n in [s.nickname, *s.aliases] if n.strip()]
        self.preview.set_reading(list(dict.fromkeys(names)), s.tolerance, list(s.settings.ignored),
                                 s.players if s.championship else None)
        self.whole.setEnabled(s.split)
        self._show_championship()
        has_result = s.result is not None and not running
        self.result_label.setVisible(has_result)
        self.result_button.setVisible(has_result)
        if has_result:
            self.result_label.setText(summary_text(
                s.player, [i.kill for i in s.items], s.clip_count("all"), s.result.completed))

    def _show_championship(self) -> None:
        """Campeonato troca o nickname pela lista e desliga Juntar kills próximas."""
        on = self.session.championship
        for w in self._single:
            w.setVisible(not on)
        for w in self._many:
            w.setVisible(on)
        was, self._loading = self._loading, True
        try:
            # a regra dos 30 s substitui a junção; a escolha do usuário fica guardada
            self.merge.setChecked(False if on else self.session.settings.merge)
        finally:
            self._loading = was
        self.merge.setEnabled(not on)

    # --- tela para a sessão ---

    def _changed(self, *_) -> None:
        if self._loading:
            return
        s = self.session
        s.start, s.end = self.start.value(), self.end.value()
        s.nickname = self.nickname.text()
        s.aliases = [a.strip() for a in self.aliases.text().split(",") if a.strip()]
        s.players = parse_players(self.players.toPlainText())
        s.tolerance = self.tolerance.value()
        s.split = self.split.isChecked()
        merge = s.settings.merge if s.championship else self.merge.isChecked()
        s.championship = self.championship.isChecked()
        s.settings = replace(s.settings, merge=merge,
                             mode=self.mode.currentData(), whole_match=self.whole.isChecked())
        self.refresh(quick=True)

    def _seconds_changed(self, *_) -> None:
        if self._loading:
            return
        s = self.session
        s.set_seconds(self.before.value(), self.after.value())
        # com um perfil ou uma análise aberta, os segundos não são o padrão do usuário
        if s.settings.last_profile is None and not self._opened:
            s.settings = replace(s.settings, before=s.before, after=s.after)
        self.refresh(quick=True)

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
        if not self._relocated(info):
            self._test_time = None
            self.keep_session()
            self.session.set_video(info)
            self._opened = False
        self.load()

    def _relocated(self, info: VideoInfo) -> bool:
        """A VOD da análise mudou de lugar e o usuário escolheu a mesma VOD?"""
        if self.session.result is None or not self.session.video_missing():
            return False
        try:
            self.session.relocate(info)
        except MediaError:
            return False
        self.keep_session()
        return True

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() and not self.running():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        files = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if files and not self.running():
            event.acceptProposedAction()
            # o Explorer fica preso até o evento acabar
            QTimer.singleShot(0, lambda: self.open_video(Path(files[0])))

    def set_match_area(self, area: MatchArea | None) -> None:
        self.session.match_area = area
        self.refresh()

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
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        new = dialog.value()
        dialog.deleteLater()
        if not accepted:
            return
        s = self.session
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
            session = Session.open(path, settings)
        except MediaError as e:
            self.show_error(notice(e.notice()))
            return
        self.keep_session()
        self.session = session
        self._opened = True
        self._test_time = None
        self._shown_video = ()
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
        self._opened = False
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
        if self.running() or self.session.problems():
            return
        if self.session.edited() and not self.ask(tr("main.replace_edited")):
            return
        self._deferred = None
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
        self._when_free(lambda: self._accept_result(result, options))

    def _when_free(self, action: Callable) -> None:
        """Nada abre por cima da pergunta de fechar."""
        if self._asking_close:
            self._deferred = action
            self.refresh()
        else:
            action()

    def _accept_result(self, result: Result, options: Options) -> None:
        replaced = self._replace_result(result)
        if replaced:
            self.session.set_result(result, options)
            self.keep_session()
        self.refresh()
        if self._closing:
            self.close()
        elif replaced:
            self.show_result()

    def _replace_result(self, result: Result) -> bool:
        """Uma contagem parcial só substitui um resultado anterior se o usuário quiser."""
        old = len(self.session.items)
        if result.completed or not old:
            return True
        if not result.kills or self._closing:
            return False
        return self.ask(tr("main.replace_partial", new=plural(len(result.kills), "kill"),
                           old=plural(old, "kill")))

    def _analysis_failed(self, n: Notice, options: Options) -> None:
        self._worker = None
        self._when_free(lambda: self._show_failure(n, options))

    def _show_failure(self, n: Notice, options: Options) -> None:
        self.refresh()
        if self._closing:
            self.close()
        else:
            self.show_error(notice(n))

    def keep_session(self) -> None:
        if self.session.result is None:
            return
        try:
            self.session.save()
        except OSError as e:
            self.show_error(tr("main.not_saved", detail=str(e)))

    def show_result(self) -> None:
        if not self.session.items:
            if self.ask(f"{no_kills_text(self.session.result)}\n\n{tr('result.add_by_hand')}"):
                self.review()
            return
        choice = self.ask_cut()
        if choice == "review":
            self.review()
        elif choice != "later":
            self.run_export(self.session.select(choice))

    def ask_cut(self) -> str:
        dialog = ResultDialog(self.session, self)
        dialog.exec()
        dialog.deleteLater()
        return dialog.choice

    def review(self) -> None:
        if self.ensure_video():
            window = ReviewWindow(self.session, self.run_export, None, self)
            window.exec()
            window.deleteLater()
            self.keep_session()
            self.load()

    def run_export(self, items: list[Item]) -> None:
        if not self.ensure_video():
            return
        dialog = ExportDialog(self.session, items, self, reader=self.reader)
        if dialog.start():
            dialog.exec()
        dialog.deleteLater()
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
        if self.settings_path is None:
            return
        try:
            store.save(self.settings_path, self.session.settings)
        except OSError as e:
            self.show_error(tr("main.not_saved", detail=str(e)))

    def closeEvent(self, event) -> None:
        if self.running() and not self._may_close():
            event.ignore()
            return
        # o nome só identifica o registro no arquivo
        self.session.settings = replace(self.session.settings, last=self.session.to_profile("last"))
        self.save_settings()
        self.keep_session()
        self.preview.abandon()
        self.jobs.stop()
        finish_all()
        event.accept()

    def _may_close(self) -> bool:
        """Pergunta se há análise em andamento; devolve True se já dá para fechar."""
        if self._closing or self._asking_close:
            return False
        self._asking_close = True
        try:
            yes = self.ask(tr("main.close_running"))
        finally:
            self._asking_close = False
        if self.running():
            if yes:
                self._closing = True
                self.cancel()
            return False
        # a análise acabou com a pergunta na tela
        action, self._deferred = self._deferred, None
        if not yes:
            if action:
                QTimer.singleShot(0, action)
            return False
        self._closing = True
        if action:
            action()
        return True
