"""Regressões da revisão final da interface (janelas)."""

import sys
import threading
import time
from dataclasses import replace

import numpy as np
import pytest
from PySide6.QtCore import QLocale, QPoint, Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from hadec import i18n
from hadec import settings as store
from hadec.analyze import Result
from hadec.gui import app as app_module
from hadec.gui import dialogs, worker
from hadec.gui.language import apply_language
from hadec.gui.main_window import MainWindow
from hadec.gui.region_dialog import RegionDialog
from hadec.gui.result_dialog import ResultDialog
from hadec.gui.review import Player, ReviewWindow
from hadec.gui.settings_dialog import SettingsDialog
from hadec.gui.widgets import seconds_spin
from hadec.media import probe
from hadec.models import Kill, Region
from hadec.session import Session
from hadec.settings import Settings

AREA = Region(0, .17, .25, .25)


def kill(t):
    return Kill(float(t), "ALECRIM", "MUSO", True, 5, 100.0)


class Fake:
    def __init__(self, kills=()):
        self.result = Result(list(kills), True, [], [])
        self.go = threading.Event()
        self.options = []

    def __call__(self, info, options, reader, progress, cancelled):
        self.options.append(options)
        while not self.go.wait(.01):
            if cancelled():
                return replace(self.result, completed=False)
        return self.result


@pytest.fixture
def make(qtbot, tmp_path, sample_video):
    windows = []

    def build(fake=None, settings=None, path=tmp_path / "s.json"):
        s = settings or replace(Settings.defaults(), language="pt", output=tmp_path)
        w = MainWindow(s, path, lambda: None, fake or Fake())
        w.shown, w.errors, w.answers, w.questions = [], [], [], []
        w.show_result = lambda: w.shown.append(1)
        w.show_error = w.errors.append
        w.ask = lambda text: w.questions.append(text) or w.answers.pop(0)
        qtbot.addWidget(w)
        windows.append(w)
        return w

    yield build
    for w in windows:
        w.ask = lambda text: True
        w.jobs.stop()
        w._worker = None


@pytest.fixture
def ready(make, sample_video):
    def build(fake=None):
        w = make(fake)
        w.open_video(sample_video())
        w.nickname.setText("ALECRIM")
        w.set_region(AREA)
        w.session.set_result(Result([kill(5), kill(15)], True, [], []))
        w.refresh()
        w.show()
        return w
    return build


def wait_idle(qtbot, w):
    qtbot.waitUntil(lambda: not w.running(), timeout=5000)


# --- I1 ---

def test_edited_work_asks_before_new_analysis(ready):
    fake = Fake([kill(1)])
    w = ready(fake)
    w.session.add_manual(9)
    w.answers.append(False)
    w.analyze_button.click()
    assert not w.running() and len(w.session.items) == 3 and len(w.questions) == 1


def test_untouched_result_does_not_ask(ready, qtbot):
    fake = Fake([kill(1)])
    fake.go.set()
    w = ready(fake)
    w.analyze_button.click()
    wait_idle(qtbot, w)
    assert not w.questions and len(w.session.items) == 1


def test_empty_cancelled_analysis_keeps_previous(ready, qtbot):
    w = ready(Fake())
    w.session.add_manual(9)
    w.answers.append(True)
    w.analyze_button.click()
    w.cancel()
    wait_idle(qtbot, w)
    assert len(w.session.items) == 3 and not w.shown


@pytest.mark.parametrize("answer, count", [(False, 2), (True, 1)])
def test_partial_result_asks_before_replacing(ready, qtbot, answer, count):
    w = ready(Fake([kill(1)]))
    w.answers.append(answer)
    w.analyze_button.click()
    w.cancel()
    wait_idle(qtbot, w)
    assert len(w.session.items) == count and len(w.questions) == 1


def test_result_belongs_to_the_analysed_options(ready, qtbot):
    fake = Fake([kill(1)])
    w = ready(fake)
    w.analyze_button.click()
    w.session.nickname = "OUTRO"
    fake.go.set()
    wait_idle(qtbot, w)
    assert w.session.player == "ALECRIM" and w.session.analyzed is fake.options[0]


# --- I2 ---

@pytest.mark.parametrize("answer", [True, False])
def test_analysis_ends_behind_the_close_question(ready, qtbot, answer):
    fake = Fake([kill(1)])
    w = ready(fake)
    w.analyze_button.click()

    def ask(text):
        fake.go.set()
        qtbot.waitUntil(lambda: not w.running(), timeout=5000)
        assert not w.shown  # nada abre por cima da pergunta
        return answer

    w.ask = ask
    w.close()
    if answer:
        qtbot.waitUntil(lambda: not w.isVisible(), timeout=2000)
        assert not w.shown
    else:
        qtbot.waitUntil(lambda: bool(w.shown), timeout=2000)
        assert w.isVisible()
    assert [i.kill.time for i in w.session.items] == [1.0]


def test_close_stops_jobs(ready):
    w = ready()
    stopped = []
    real = w.jobs.stop
    w.jobs.stop = lambda: stopped.append(1) or real()
    w.close()
    assert stopped


# --- I4 ---

def test_player_slider_seeks_by_click_and_key(qtbot, sample_video):
    p = Player()
    qtbot.addWidget(p)
    p.resize(600, 400)
    p.show()
    p.load(sample_video(), 30.0)
    p.seek(2.0)
    qtbot.waitUntil(lambda: abs(p.position() - 2) < .2, timeout=10000)
    s = p.slider
    qtbot.mouseClick(s, Qt.MouseButton.LeftButton, pos=QPoint(s.width() // 2, s.height() // 2))
    qtbot.waitUntil(lambda: abs(p.position() - 15) < 1, timeout=5000)
    qtbot.keyClick(s, Qt.Key.Key_Home)
    qtbot.waitUntil(lambda: p.position() < .2, timeout=5000)


def test_player_steps_and_typed_time(qtbot, sample_video):
    p = Player()
    qtbot.addWidget(p)
    p.load(sample_video(), 30.0)
    p.seek(10.0)
    qtbot.waitUntil(lambda: abs(p.position() - 10) < .2, timeout=10000)
    p.steps[5].click()
    qtbot.waitUntil(lambda: abs(p.position() - 15) < .2, timeout=5000)
    p.steps[-1].click()
    qtbot.waitUntil(lambda: abs(p.position() - 14) < .2, timeout=5000)
    p.time.setValue(21)
    qtbot.waitUntil(lambda: abs(p.position() - 21) < .2, timeout=5000)


def test_position_works_without_playback(qtbot, tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"nada" * 100)
    p = Player()
    qtbot.addWidget(p)
    with qtbot.waitSignal(p.failed, timeout=10000):
        p.load(bad, 100.0)
    p.time.setValue(42)
    assert p.position() == 42 and p.slider.value() == 42000
    p.steps[1].click()
    assert p.position() == 43


# --- I5 ---

def test_windows_fit_the_screen(ready, qtbot):
    w = ready()
    area = w.screen().availableGeometry()
    dialogs_ = [ReviewWindow(w.session, lambda i: None, None), SettingsDialog(w.session.settings),
                RegionDialog(w.session.video, AREA, ["F"], 80, [], lambda: None)]
    for x in (w, *dialogs_):
        qtbot.addWidget(x)
        x.show()
        limit = 900 if isinstance(x, ReviewWindow) else area.width()  # fontes do offscreen são largas
        assert x.width() <= limit and x.height() <= area.height() - 30, type(x).__name__
    for d in dialogs_:
        d.reject()
    assert area.contains(w.geometry())


# --- configurações que não puderam ser lidas ---

def test_without_settings_path_nothing_is_written(make, tmp_path):
    w = make(path=None)
    w.close()
    assert not w.errors


# --- menores ---

def test_drag_while_loading_still_shows_new_frame(qtbot, sample_video):
    d = RegionDialog(probe(sample_video()), AREA, ["F"], 80, [], lambda: None)
    qtbot.addWidget(d)
    d.show()
    qtbot.waitUntil(lambda: d.view.has_image() and d.test_button.isEnabled(), timeout=10000)
    old = d.view.image().copy()
    d.time.setValue(20)
    d.view.changed.emit()
    assert not d.test_button.isEnabled()
    qtbot.waitUntil(lambda: d.test_button.isEnabled(), timeout=10000)
    assert not np.array_equal(d.view.image(), old)
    d.reject()


def test_old_test_result_is_dropped(qtbot, sample_video):
    go = threading.Event()

    class Slow:
        def read(self, image):
            go.wait(5)
            raise RuntimeError("antigo")

    d = RegionDialog(probe(sample_video()), AREA, ["F"], 80, [], Slow)
    qtbot.addWidget(d)
    d.show()
    qtbot.waitUntil(lambda: d.test_button.isEnabled(), timeout=10000)
    d.test_button.click()
    d.view.changed.emit()
    go.set()
    qtbot.wait(200)
    assert "antigo" not in d.status.text()
    d.reject()


def test_closing_area_dialog_does_not_freeze(qtbot, sample_video):
    go = threading.Event()

    def slow():
        go.wait(5)
        raise RuntimeError("x")

    d = RegionDialog(probe(sample_video()), AREA, ["F"], 80, [], slow)
    qtbot.addWidget(d)
    d.show()
    qtbot.waitUntil(lambda: d.test_button.isEnabled(), timeout=10000)
    d.test_button.click()
    start = time.monotonic()
    d.reject()
    assert time.monotonic() - start < 1
    go.set()
    worker.finish_all()


def test_seconds_reach_the_file_on_close(ready):
    w = ready()
    w.before.setValue(3.0)
    w.close()
    assert Session.open(w.session.file(), w.session.settings).items[0].before == 3.0


def test_no_kills_offers_review(ready):
    w = ready()
    w.session.set_result(Result([], True, [], []))
    reviewed = []
    w.review = lambda: reviewed.append(1)
    w.answers += [False, True]
    MainWindow.show_result(w)
    assert not reviewed
    MainWindow.show_result(w)
    assert reviewed


def test_choosing_the_moved_video_keeps_kills(ready, tmp_path):
    w = ready()
    moved = tmp_path / "movida.mp4"
    w.session.video.path.rename(moved)
    w.open_video(moved)
    assert len(w.session.items) == 2 and w.session.video.path == moved


def test_missing_video_shows_empty_preview(ready, tmp_path):
    w = ready()
    saved = w.session.save()
    w.session.video.path.rename(tmp_path / "longe.mp4")
    asked = []
    w.ask_video = lambda: asked.append(1)
    w.open_analysis(saved)
    assert asked and len(w.session.items) == 2
    assert not w.preview.view.has_image() and w.preview.choose_button.isVisible()


def test_opened_analysis_does_not_change_defaults(ready):
    w = ready()
    w.open_analysis(w.session.save())
    w.before.setValue(2.0)
    assert w.session.settings.before == 8.0 and w.session.before == 2.0


def test_fields_are_remembered(ready, make):
    w = ready()
    w.tolerance.setValue(71)
    w.close()
    s, _ = store.load(w.settings_path)
    again = make(settings=s)
    assert (again.nickname.text(), again.tolerance.value(), again.session.region) == (
        "ALECRIM", 71, AREA)


def test_typing_does_not_write_to_the_folder(ready, monkeypatch):
    w = ready()
    calls = []
    monkeypatch.setattr("hadec.session.can_write", lambda p: calls.append(p) or True)
    w.nickname.setText("OUTRO NOME")
    w.nickname.setText("MAIS UM")
    assert not calls
    w.refresh()
    assert calls


def test_qt_texts_and_numbers_follow_the_language(qtbot):
    apply_language("pt")
    assert QApplication.translate("QPlatformTheme", "Cancel") == "Cancelar"
    assert seconds_spin(8.5).text() == "8,5 s"
    apply_language("en")
    assert QApplication.translate("QPlatformTheme", "Cancel") == "Cancel"
    assert seconds_spin(8.5).text() == "8.5 s"
    assert i18n.tr("common.no") == "No"
    apply_language("pt")


def test_language_change_updates_numbers(ready):
    w = ready()
    w.session.settings = replace(w.session.settings, language="en")
    w.build()
    assert w.before.text() == "8.0 s"
    w.session.settings = replace(w.session.settings, language="pt")
    w.build()
    assert w.before.text() == "8,0 s"


def test_seconds_snap_to_half(qtbot):
    s = seconds_spin(1.0)
    qtbot.addWidget(s)
    s.lineEdit().setText(QLocale().toString(8.3, "f", 1) + " s")
    s.interpretText()
    assert s.value() == 8.5


def test_names_are_plain_text(ready, qtbot):
    w = ready()
    d = ResultDialog(w.session)
    qtbot.addWidget(d)
    labels = [w.result_label, w.problems, d.text, d.warnings]
    assert all(x.textFormat() == Qt.TextFormat.PlainText for x in labels)
    assert dialogs.box(None, "<b>x</b>").textFormat() == Qt.TextFormat.PlainText


def test_dialogs_are_released(ready, qtbot, monkeypatch):
    w = ready()
    monkeypatch.setattr(QDialog, "exec", lambda self: 0)
    monkeypatch.setattr(Player, "load", lambda self, path, duration: None)
    for _ in range(3):
        w.review()
        w.open_settings()
        w.ask_cut()
    worker.finish_all()
    qtbot.wait(50)
    assert len(w.findChildren(QDialog)) == 0


def test_marking_all_does_not_move_the_player(ready, qtbot):
    w = ready()
    r = ReviewWindow(w.session, lambda i: None)
    qtbot.addWidget(r)
    seeks = []
    r.player.seek = seeks.append
    r.none_button.click()
    assert not seeks and not any(i.selected for i in w.session.items)
    r.add_button.click()
    assert not seeks and r.table.rowCount() == 3
    r.reject()


def test_review_window_waits_for_its_jobs(ready, qtbot, monkeypatch):
    go = threading.Event()
    ended = []

    def slow(info, cut):
        go.wait(.3)
        ended.append(1)
        return 0.0

    monkeypatch.setattr("hadec.gui.review.real_start", slow)
    w = ready()
    r = ReviewWindow(w.session, lambda i: None)
    qtbot.addWidget(r)
    r.reject()
    assert len(ended) == 1


def test_unexpected_error_is_logged_and_shown(tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(app_module.dialogs, "show_error", lambda parent, text: shown.append(text))
    hook = app_module.error_hook(tmp_path / "erros.log")
    try:
        raise RuntimeError("quebrou")
    except RuntimeError:
        hook(*sys.exc_info())
        hook(*sys.exc_info())
    log = (tmp_path / "erros.log").read_text(encoding="utf-8")
    assert log.count("RuntimeError: quebrou") == 2 and len(shown) == 1


def test_second_instance_is_refused(tmp_path):
    first = app_module.single_instance(tmp_path / "x" / "hadec.lock")
    assert first is not None
    assert app_module.single_instance(tmp_path / "x" / "hadec.lock") is None
    first.unlock()


def test_restored_settings_message(qtbot, tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    assert app_module.start_settings(path)[1:] == (path, None)
    path.write_text("{", encoding="utf-8")
    s, used, message = app_module.start_settings(path)
    assert used == path and message == "main.settings_restored"

    def fail(p):
        raise PermissionError

    monkeypatch.setattr(app_module.store, "load", fail)
    s, used, message = app_module.start_settings(path)
    assert used is None and message == "main.settings_unreadable"


def test_long_paths_wrap(ready):
    w = ready()
    assert all(isinstance(x, QLabel) for x in (w.result_label, w.problems))


def test_owner_destroyed_while_a_job_finishes(qtbot):
    import shiboken6
    from PySide6.QtCore import QObject

    owner = QObject()
    jobs = worker.Jobs(owner)
    seen = []

    class Last(dict):
        def __delitem__(self, key):  # a janela some no meio da limpeza
            super().__delitem__(key)
            shiboken6.delete(owner)
            seen.append(1)

    jobs._running = Last()
    jobs.start(lambda progress, cancelled: 1, lambda r: None, lambda n: None)
    with qtbot.captureExceptions() as errors:
        qtbot.waitUntil(lambda: bool(seen), timeout=5000)
        qtbot.wait(20)
    assert not errors
