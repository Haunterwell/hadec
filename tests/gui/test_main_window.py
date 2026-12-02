import threading
import time
from dataclasses import replace

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent

from hadec import settings as store
from hadec.analyze import Result
from hadec.gui.main_window import MainWindow, SharedReader, remaining
from hadec.gui.widgets import Switch
from hadec.i18n import tr
from hadec.matches import CLOCK, CODE, MatchArea
from hadec.models import Kill, Notice, Region
from hadec.settings import Profile, Settings

AREA = Region(0, .17, .25, .25)
KILLS = [Kill(5.0, "ALECRIM", "MUSO", True, 4, 100.0)]


class FakeAnalyze:
    """Análise controlada pelo teste."""

    def __init__(self, result=None, error=None, steps=1):
        self.result = result or Result(KILLS, True, [], [])
        self.error, self.steps = error, steps
        self.calls, self.go, self.finished = [], threading.Event(), False
        self.go.set()

    def __call__(self, info, options, reader, progress, cancelled):
        self.calls.append((info, options, reader))
        error = self.error.pop(0) if isinstance(self.error, list) and self.error else None
        if error:
            raise error
        progress(0.5)
        while not self.go.wait(0.01):
            if cancelled():
                time.sleep(0.1)
                self.finished = True
                return replace(self.result, completed=False)
        self.finished = True
        return self.result


@pytest.fixture
def make(qtbot, tmp_path):
    windows = []

    def build(analyze=None, settings=None, ready=None):
        s = settings or replace(Settings.defaults(), language="pt", output=tmp_path)
        w = MainWindow(s, tmp_path / "cfg" / "settings.json", lambda: "leitor",
                       analyze or FakeAnalyze())
        w.shown, w.errors, w.answers, w.questions = [], [], [], []
        w.show_result = lambda: w.shown.append(w.session.result)
        w.show_error = w.errors.append
        w.ask = lambda text: w.questions.append(text) or w.answers.pop(0)
        qtbot.addWidget(w)
        if ready:
            w.open_video(ready)
            w.nickname.setText("ALECRIM")
            w.set_region(AREA)
        w.show()
        windows.append(w)
        return w

    yield build
    for w in windows:
        w.jobs.stop()


def test_title(make):
    assert make().windowTitle() == "HADEC - Deadlock vod cut"


def test_blocked_until_ready(make, sample_video):
    w = make()
    assert not w.analyze_button.isEnabled()
    for code in ("no_video", "no_nickname", "no_region"):
        assert tr(f"problem.{code}") in w.problems.text()
    w.open_video(sample_video())
    assert tr("problem.no_video") not in w.problems.text()
    w.nickname.setText("F")
    assert tr("problem.no_nickname") not in w.problems.text()
    assert not w.analyze_button.isEnabled()
    w.set_region(AREA)
    assert w.analyze_button.isEnabled() and w.problems.text() == ""


def test_bad_output_blocks(make, sample_video, tmp_path):
    w = make(settings=replace(Settings.defaults(), language="pt", output=None), ready=sample_video())
    assert not w.analyze_button.isEnabled() and tr("problem.no_output") in w.problems.text()
    w.set_output(tmp_path)
    assert w.analyze_button.isEnabled()
    w.session.settings = replace(w.session.settings, output=tmp_path / "sumiu")
    w.refresh()
    assert not w.analyze_button.isEnabled()


def test_bad_range_blocks(make, sample_video):
    w = make(ready=sample_video())
    w.start.setValue(20)
    w.end.setValue(10)
    assert tr("problem.bad_range") in w.problems.text() and not w.analyze_button.isEnabled()


def drop(w, path):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path))])
    w.dropEvent(QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, data,
                           Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))


def test_drop(make, sample_video, qtbot):
    w = make()
    path = sample_video(name="com espaço é.mp4")
    drop(w, path)
    qtbot.waitUntil(lambda: w.session.video is not None, timeout=5000)
    assert w.session.video.path == path and "com espaço é.mp4" in w.preview.video_label.text()
    assert w.end.value() == pytest.approx(w.session.video.duration, abs=.01)


def test_invalid_video_keeps_current(make, sample_video, tmp_path):
    w = make(ready=sample_video())
    current = w.session.video
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"nada")
    w.open_video(bad)
    assert w.errors and w.session.video == current


def test_other_video_keeps_player(make, sample_video):
    w = make(ready=sample_video())
    w.open_video(sample_video(name="b.mp4"))
    assert w.nickname.text() == "ALECRIM" and w.analyze_button.isEnabled()


PROFILES = [Profile("A", "NICKA", ["A2"], 90.0, AREA, 1.0, 2.5),
            Profile("B", "NICKB", [], 70.0, None, 3.0, 4.0)]


def with_profiles(tmp_path, last=None):
    return replace(Settings.defaults(), language="pt", output=tmp_path, profiles=PROFILES,
                   last_profile=last)


def test_profile_fills_fields(make, tmp_path):
    w = make(settings=with_profiles(tmp_path))
    w.profile.setCurrentIndex(w.profile.findData("A"))
    assert (w.nickname.text(), w.aliases.text(), w.tolerance.value()) == ("NICKA", "A2", 90)
    assert (w.before.value(), w.after.value(), w.session.region) == (1.0, 2.5, AREA)
    w.profile.setCurrentIndex(w.profile.findData("B"))
    assert (w.nickname.text(), w.session.region) == ("NICKB", None)


def test_last_profile_is_loaded(make, tmp_path):
    w = make(settings=with_profiles(tmp_path, "B"))
    assert w.nickname.text() == "NICKB" and w.profile.currentData() == "B"
    assert make(settings=with_profiles(tmp_path, "sumiu")).profile.currentData() is None


def test_save_profile(make, sample_video):
    w = make(ready=sample_video())
    w.ask_text = lambda title, label, text: "Novo"
    w.save_profile()
    assert w.session.settings.profiles == [w.session.to_profile("Novo")]
    assert w.profile.currentData() == "Novo"
    w.nickname.setText("OUTRO")
    w.answers.append(True)  # substituir
    w.save_profile()
    assert [p.nickname for p in w.session.settings.profiles] == ["OUTRO"]
    assert store.load(w.settings_path)[0].profiles == w.session.settings.profiles


def test_remaining():
    assert remaining(10, 0.02) is None and remaining(10, 0.03) is None
    assert remaining(60, 0.25) == 180
    assert remaining(60, 1.0) == 0


def test_analysis(make, sample_video, qtbot, tmp_path):
    fake = FakeAnalyze()
    w = make(fake, ready=sample_video())
    w.aliases.setText(" G , ,ALECRIM")
    w.before.setValue(2.0)
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)
    info, options, reader = fake.calls[0]
    assert options.names == ["ALECRIM", "G"] and reader == "leitor"
    assert w.session.result.kills == KILLS and w.session.items[0].before == 2.0
    assert w.analyze_button.isEnabled() and not w.running()
    assert list((tmp_path / "appdata" / "HADEC" / "analises").glob("*.json"))


def test_progress_and_cancel(make, sample_video, qtbot):
    fake = FakeAnalyze()
    fake.go.clear()
    w = make(fake, ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: w.progress.value() == 500, timeout=5000)
    assert w.eta.text() and not w.form.isEnabled() and not w.analyze_button.isVisible()
    qtbot.mouseClick(w.cancel_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)
    assert w.session.result.kills == KILLS and not w.session.result.completed
    assert w.form.isEnabled() and w.analyze_button.isVisible()


def test_no_drop_while_running(make, sample_video, qtbot):
    fake = FakeAnalyze()
    fake.go.clear()
    w = make(fake, ready=sample_video())
    current = w.session.video
    w.analyze_button.click()
    drop(w, sample_video(name="b.mp4"))
    assert w.session.video == current
    fake.go.set()
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)


def test_failure_is_shown(make, sample_video, qtbot):
    fake = FakeAnalyze(error=[RuntimeError("quebrou")])
    w = make(fake, ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(w.errors), timeout=5000)
    assert "quebrou" in w.errors[0] and not w.shown


def test_new_analysis_failure_keeps_old_result(make, sample_video, qtbot):
    fake = FakeAnalyze()
    w = make(fake, ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)
    fake.error = [RuntimeError("x")]
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(w.errors), timeout=5000)
    assert w.session.result.kills == KILLS


def test_close_while_running_no(make, sample_video, qtbot):
    fake = FakeAnalyze()
    fake.go.clear()
    w = make(fake, ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(fake.calls), timeout=5000)
    w.answers.append(False)
    assert not w.close() and w.isVisible() and w.running()
    fake.go.set()
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)


def test_close_while_running_yes(make, sample_video, qtbot, tmp_path):
    fake = FakeAnalyze()
    fake.go.clear()
    w = make(fake, ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(fake.calls), timeout=5000)
    w.answers.append(True)
    w.close()
    assert len(w.questions) == 1
    qtbot.waitUntil(lambda: not w.isVisible(), timeout=5000)
    assert fake.finished and not w.shown
    # o que já foi achado fica guardado
    assert list((tmp_path / "appdata" / "HADEC" / "analises").glob("*.json"))


def test_saved_on_close(make, sample_video, tmp_path):
    w = make(ready=sample_video())
    w.before.setValue(3.5)
    w.merge.setChecked(False)
    w.mode.setCurrentIndex(w.mode.findData("both"))
    w.close()
    s, restored = store.load(w.settings_path)
    assert (s.before, s.merge, s.mode, s.output, restored) == (
        3.5, False, "both", tmp_path, False)


def test_profile_seconds_do_not_become_defaults(make, tmp_path):
    w = make(settings=with_profiles(tmp_path))
    w.profile.setCurrentIndex(w.profile.findData("A"))
    w.close()
    s, _ = store.load(w.settings_path)
    assert (s.before, s.last_profile) == (8.0, "A")


def test_warnings_code_is_translated(make, sample_video, qtbot):
    w = make(FakeAnalyze(Result(KILLS, False, [Notice("truncated", "m", {"name": "v"})], [])),
             ready=sample_video())
    w.analyze_button.click()
    qtbot.waitUntil(lambda: bool(w.shown), timeout=5000)
    assert w.result_button.isEnabled() and w.result_button.isVisible()


def test_shared_reader_is_made_once():
    made = []

    def factory(device):
        time.sleep(0.05)
        made.append(1)
        return object()

    shared, got = SharedReader(factory), []
    threads = [threading.Thread(target=lambda: got.append(shared())) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(made) == 1 and len(set(map(id, got))) == 1


def test_startup_is_light():
    import subprocess
    import sys
    code = ("import sys, hadec.gui.main_window; "
            "assert not {'rapidocr', 'onnxruntime'} & set(sys.modules)")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_reader_is_made_again_when_the_choice_changes():
    made, choice = [], ["cpu"]
    shared = SharedReader(lambda device: made.append(device) or object(), lambda: choice[0])
    first = shared()
    assert shared() is first
    choice[0] = "gpu"
    assert shared() is not first and shared() is shared() and made == ["cpu", "gpu"]


def test_reader_follows_the_settings(qtbot, tmp_path, monkeypatch):
    import hadec.gui.main_window as mod
    made = []
    monkeypatch.setattr(mod, "_new_reader", lambda device: made.append(device) or object())
    w = MainWindow(Settings(language="pt", ocr="gpu"), tmp_path / "s.json")
    qtbot.addWidget(w)
    w.reader()
    assert made == ["gpu"]


def test_whole_match_needs_split(make):
    w = make()
    assert not w.split.isChecked() and not w.whole.isEnabled()
    w.split.setChecked(True)
    assert w.whole.isEnabled() and w.session.split
    w.whole.setChecked(True)
    assert w.session.settings.whole_match is True


def test_split_without_clock_blocks(make, sample_video):
    w = make(ready=sample_video())
    assert w.analyze_button.isEnabled()
    w.split.setChecked(True)
    assert not w.analyze_button.isEnabled()
    assert "relógio" in w.problems.text().casefold()
    w.set_match_area(MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1)))
    assert w.analyze_button.isEnabled()


def test_profile_keeps_split_and_clock(make, sample_video):
    w = make(ready=sample_video())
    w.split.setChecked(True)
    w.set_match_area(MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1)))
    w.ask_text = lambda title, label, text: "Com partidas"
    w.save_profile()
    p = w.session.settings.profiles[0]
    assert p.split and p.match_area == MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))


def test_preview_match_is_used(make, sample_video):
    area = MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))
    w = make(ready=sample_video())
    w.split.setChecked(True)
    w.preview.match_changed.emit(area)
    assert w.session.match_area == area and w.analyze_button.isEnabled()


# --- modelo C ---

def test_window_has_preview_and_side_panel(make, sample_video, qtbot):
    w = make(ready=sample_video())
    assert w.preview.isVisible() and isinstance(w.split, Switch) and isinstance(w.merge, Switch)
    assert isinstance(w.whole, Switch)
    qtbot.waitUntil(w.preview.view.has_image, timeout=10000)
    assert w.preview.view.region() == AREA
    assert w.profile.isVisible() and w.settings_button.isVisible()


def test_empty_window_preview_asks_for_video(make, monkeypatch):
    w = make()
    chosen = []
    monkeypatch.setattr(w, "choose_video", lambda: chosen.append(1))
    w.preview.choose_video.emit()
    assert chosen and w.preview.choose_button.isVisible()


def test_settings_button_opens_settings(make, monkeypatch):
    w = make()
    opened = []
    monkeypatch.setattr(w, "open_settings", lambda: opened.append(1))
    w.settings_button.click()
    assert opened


def test_preview_area_sets_session_region(make, sample_video, qtbot):
    w = make(ready=sample_video())
    qtbot.waitUntil(w.preview.view.has_image, timeout=10000)
    w.set_region(None)
    assert not w.analyze_button.isEnabled()
    w.preview.region_changed.emit(Region(.1, .2, .3, .3))
    assert w.session.region == Region(.1, .2, .3, .3) and w.analyze_button.isEnabled()


def test_split_shows_clock_in_preview(make, sample_video):
    w = make(ready=sample_video())
    assert not w.preview.clock_option.isVisible()
    w.split.setChecked(True)
    assert w.preview.clock_option.isVisible()
    assert "relógio" in w.problems.text().casefold()


def test_preview_keeps_its_moment(make, sample_video, qtbot):
    w = make(ready=sample_video())
    qtbot.waitUntil(w.preview.test_button.isEnabled, timeout=10000)
    w.preview.time.setValue(7)
    w.nickname.setText("MUSO")
    w.set_output(w.session.settings.output)
    assert w.preview.current_time() == 7


def test_preview_is_locked_while_running(make, sample_video, qtbot):
    fake = FakeAnalyze()
    fake.go.clear()
    w = make(fake, ready=sample_video())
    w.start_analysis()
    qtbot.waitUntil(lambda: bool(fake.calls), timeout=5000)
    assert w.running()
    for x in (w.preview, w.start, w.end, w.nickname, w.split):
        assert not x.isEnabledTo(w), x
    w.cancel()
    qtbot.waitUntil(lambda: not w.running(), timeout=5000)
    for x in (w.preview, w.start, w.end, w.nickname, w.split):
        assert x.isEnabledTo(w), x


@pytest.mark.parametrize("language", ["pt", "en"])
def test_window_fits_small_screen(make, sample_video, language, tmp_path):
    w = make(settings=replace(Settings.defaults(), language=language, output=tmp_path),
             ready=sample_video())
    w.split.setChecked(True)
    hint = w.minimumSizeHint()
    assert hint.width() <= 1366 and hint.height() <= 728


# --- Campeonato ---

def test_championship_swaps_fields(make, sample_video):
    w = make(ready=sample_video())
    assert not w.players.isVisible() and w.nickname.isVisible()
    w.championship.setChecked(True)
    assert w.players.isVisible() and not w.nickname.isVisible() and not w.aliases.isVisible()
    assert w.tolerance.isVisible()
    assert not w.merge.isEnabled() and not w.merge.isChecked() and w.session.settings.merge
    assert tr("problem.no_players") in w.problems.text()
    assert tr("problem.no_nickname") not in w.problems.text()
    w.players.setPlainText("ALECRIM, ALECR1M\nMUSO")
    assert w.session.players == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    assert w.session.championship and w.analyze_button.isEnabled()
    w.players.setPlainText("ALECRIM\nalecrim")
    assert tr("problem.duplicate_player") in w.problems.text()
    w.championship.setChecked(False)
    assert w.merge.isEnabled() and w.merge.isChecked() and w.nickname.isVisible()
    assert not w.players.isVisible()


def test_championship_keeps_merge_choice(make, sample_video):
    w = make(ready=sample_video())
    w.merge.setChecked(False)
    w.championship.setChecked(True)
    w.championship.setChecked(False)
    assert not w.merge.isChecked() and not w.session.settings.merge


def test_championship_is_saved_in_profile(make, sample_video, tmp_path):
    w = make(ready=sample_video())
    w.championship.setChecked(True)
    w.players.setPlainText("ALECRIM, ALECR1M\nMUSO")
    w.ask_text = lambda title, label, text: "Copa"
    w.save_profile()
    saved = store.load(w.settings_path)[0].profiles[0]
    assert saved.championship and saved.players == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    again = make(settings=store.load(w.settings_path)[0])
    assert again.championship.isChecked() and again.players.isVisible()
    assert again.players.toPlainText() == "ALECRIM, ALECR1M\nMUSO"


@pytest.mark.parametrize("language", ["pt", "en"])
def test_window_fits_small_screen_with_players(make, sample_video, language, tmp_path):
    w = make(settings=replace(Settings.defaults(), language=language, output=tmp_path),
             ready=sample_video())
    w.split.setChecked(True)
    w.championship.setChecked(True)
    hint = w.minimumSizeHint()
    assert hint.width() <= 1366 and hint.height() <= 728
