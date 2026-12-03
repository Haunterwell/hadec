"""Pergunta de corte e exportação."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QPlainTextEdit,
                               QProgressBar, QPushButton, QVBoxLayout)

from ..analyze import Result
from ..export import ExportReport, export, export_matches, export_players
from ..i18n import notice, players_summary, plural, summary_text, tr
from ..matches import video_look
from ..models import Notice
from ..session import Item, Session, can_write
from .dialogs import TITLE, ask
from .widgets import card, plain
from .worker import Jobs, Worker


def no_kills_text(result: Result) -> str:
    lines = [tr("result.none")]
    if not result.completed:
        lines.append(tr("summary.partial"))
    if result.common_names:
        lines.append(tr("result.common", names=", ".join(result.common_names)))
    lines += [notice(w) for w in result.warnings]
    return "\n\n".join(lines)


def result_summary(session: Session) -> str:
    """A contagem da análise: por jogador no Campeonato, do jogador no modo normal."""
    kills = [i.kill for i in session.items]
    clips, completed = session.clip_count("all"), session.result.completed
    if session.by_player():
        return players_summary(kills, clips, completed)
    return summary_text(session.player, kills, clips, completed)


class ResultDialog(QDialog):
    """Informa quantas kills o jogador fez e pergunta se é para cortar todas."""

    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self.choice = "later"
        self.setWindowTitle(TITLE)
        kills = [i.kill for i in session.items]
        sure = sum(k.confirmed for k in kills)
        summary = result_summary(session)
        self.text = plain(f"{summary}\n{tr('result.question')}")
        self.text.setObjectName("question")
        self.text.setWordWrap(True)
        self.warnings = plain("\n".join(notice(w) for w in session.result.warnings))
        self.warnings.setObjectName("problems")
        self.warnings.setWordWrap(True)
        self.warnings.setVisible(bool(self.warnings.text()))

        self.all_button = self._button(tr("result.all", n=len(kills)), "all")
        self.all_button.setProperty("primary", True)
        self.all_button.setDefault(True)
        self.confirmed_button = self._button(tr("result.confirmed", n=sure), "confirmed")
        self.confirmed_button.setVisible(0 < sure < len(kills))
        self.review_button = self._button(tr("result.review"), "review")
        self.later_button = self._button(tr("result.later"), "later")

        row = QHBoxLayout()
        row.addWidget(self.later_button)
        row.addStretch(1)
        row.addWidget(self.review_button)
        row.addWidget(self.confirmed_button)
        row.addWidget(self.all_button)
        block = card()
        block.layout().addWidget(self.text)
        block.layout().addWidget(self.warnings)
        layout = QVBoxLayout(self)
        layout.addWidget(block)
        layout.addSpacing(8)
        layout.addLayout(row)
        self.setMinimumWidth(560)

    def _button(self, text: str, choice: str) -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(lambda: self._choose(choice))
        return button

    def _choose(self, choice: str) -> None:
        self.choice = choice
        self.accept()


class ExportDialog(QDialog):
    def __init__(self, session: Session, items: list[Item], parent=None,
                 export: Callable = export, export_matches: Callable = export_matches,
                 look: Callable | None = None, reader: Callable | None = None,
                 export_players: Callable = export_players):
        super().__init__(parent)
        self._session, self._items, self._export = session, items, export
        self._export_matches, self._look, self._reader = export_matches, look, reader
        self._export_players = export_players
        self._jobs = Jobs(self)
        self._worker: Worker | None = None
        self._cancelled = self._closing = False
        self._folder: Path | None = None
        self.setWindowTitle(tr("export.title"))
        self.text = plain()
        self.text.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setAccessibleName(tr("export.title"))
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName(tr("export.details"))
        self.details.setVisible(False)
        self.cancel_button = QPushButton(tr("common.cancel"))
        self.cancel_button.clicked.connect(self._cancel)
        self.folder_button = QPushButton(tr("export.open_folder"))
        self.folder_button.setEnabled(False)
        self.folder_button.clicked.connect(self._open_folder)
        self.close_button = QPushButton(tr("common.close"))
        self.close_button.setVisible(False)
        self.close_button.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.folder_button)
        row.addWidget(self.cancel_button)
        row.addWidget(self.close_button)
        block = card()
        block.layout().addWidget(self.text)
        block.layout().addWidget(self.progress)
        block.layout().addWidget(self.details, 1)
        layout = QVBoxLayout(self)
        layout.addWidget(block, 1)
        layout.addLayout(row)
        self.setMinimumWidth(560)

    def running(self) -> bool:
        return self._worker is not None

    def start(self) -> bool:
        """Começa a exportar; devolve False se o usuário desistiu de escolher a pasta."""
        if not self._ensure_folder():
            self.reject()
            return False
        s = self._session
        try:
            self._folder = s.output_folder()
            self._folder.mkdir(exist_ok=True)
        except OSError as e:
            self._failed(Notice("internal", str(e), {"detail": str(e)}))
            return True
        settings, info, player, folder = s.settings, s.video, s.player, self._folder
        cuts, job, matches = s.cuts(self._items), self._export, self._export_matches
        players = s.player_cuts(self._items) if s.by_player() else None
        by_player, count = self._export_players, len(cuts)
        if players is not None:
            count = sum(len(c) for c in players.values())
        clips, joined = settings.mode in ("clips", "both"), settings.mode in ("joined", "both")
        area = s.match_area if s.split else None
        items, margin = list(self._items), (s.before, s.after)
        look, reader = self._look, self._reader

        def work(progress, cancelled) -> ExportReport:
            if area is not None:
                jobs = s.match_jobs(items, look or video_look(info, area, reader()), area.kind,
                                    cancelled)
                if cancelled():
                    return ExportReport()
                if jobs:
                    return matches(info, jobs, player, folder, clips, joined,
                                   settings.whole_match, margin, progress, cancelled,
                                   settings.pattern, language=settings.language)
            if players is not None:
                report = by_player(info, players, folder, clips, joined, progress, cancelled,
                                   settings.pattern)
            else:
                report = job(info, cuts, player, folder, clips, joined, progress, cancelled,
                             settings.pattern)
            if area is not None:
                report.warnings.insert(0, Notice(
                    "no_matches", "Não achei o relógio; os clipes ficaram direto na pasta."))
            return report

        self.text.setText(tr("export.splitting") if area is not None else
                          tr("export.running", clips=plural(count, "clip"), folder=str(folder)))
        self.progress.setValue(0)
        self._worker = self._jobs.start(work, self._done, self._failed,
                                        lambda p: self.progress.setValue(round(p * 1000)))
        return True

    def _ensure_folder(self) -> bool:
        output = self._session.settings.output
        while output is None or not output.is_dir() or not can_write(output):
            output = self.choose_folder()
            if output is None:
                return False
            if output.is_dir() and can_write(output):
                self._session.settings = replace(self._session.settings, output=output)
        return True

    def choose_folder(self) -> Path | None:
        folder = QFileDialog.getExistingDirectory(self, tr("export.choose_folder"))
        return Path(folder) if folder else None

    def ask(self, text: str) -> bool:
        return ask(self, text)

    def _cancel(self) -> None:
        if self._worker:
            self._cancelled = True
            self._worker.cancel()
            self.cancel_button.setEnabled(False)
            self.text.setText(tr("main.cancelling"))

    def _done(self, report: ExportReport) -> None:
        self._worker = None
        if self._closing:
            self.reject()
            return
        text = tr("export.done", clips=plural(len(report.files), "file"), folder=str(self._folder))
        if report.matches:
            text += " " + (tr("export.one_match") if report.matches == 1 else
                           tr("export.matches", n=report.matches))
        if report.failures:
            text += " " + plural(len(report.failures), "failure")
        if self._cancelled:
            text = tr("export.cancelled") + " " + text
        self.text.setText(text)
        lines = [notice(w) for w in report.warnings]
        lines += [f"{name}: {notice(n)}" for name, n in report.failures]
        lines += [f.name for f in report.files]
        self._finish(lines)

    def _failed(self, n: Notice) -> None:
        self._worker = None
        if self._closing:
            self.reject()
        elif n.code == "no_folder" and not self._cancelled:
            chosen = self.choose_folder()
            if chosen is None:
                self._show_failure(n)
                return
            self._session.settings = replace(self._session.settings, output=chosen)
            self.start()
        else:
            self._show_failure(n)

    def _show_failure(self, n: Notice) -> None:
        self.text.setText(tr("export.failed"))
        self._finish([notice(n)])

    def _finish(self, lines: list[str]) -> None:
        self.details.setPlainText("\n".join(lines))
        self.details.setVisible(bool(lines))
        self.progress.setVisible(False)
        self.cancel_button.setVisible(False)
        self.close_button.setVisible(True)
        self.close_button.setDefault(True)
        self.folder_button.setEnabled(bool(self._folder and self._folder.is_dir()))

    def _open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._folder)))

    def reject(self) -> None:
        if not self.running():
            super().reject()
        elif not self._closing and self.ask(tr("export.close_running")):
            self._closing = True
            if self.running():
                self._cancel()
            else:
                super().reject()

    def done(self, code: int) -> None:
        self._jobs.stop()
        super().done(code)
