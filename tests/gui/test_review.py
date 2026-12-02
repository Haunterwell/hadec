from dataclasses import replace

import pytest
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from hadec.analyze import Result
from hadec.gui import review as module
from hadec.gui.main_window import MainWindow
from hadec.gui.review import Player, ReviewWindow
from hadec.media import probe
from hadec.models import Kill, Region
from hadec.session import Session
from hadec.settings import Settings


def kill(t, ok=True):
    return Kill(float(t), "ALECRIM", f"MUSO{t}", ok, 5, 97.0 if ok else 81.0)


class FakePlayer(QWidget):
    failed = Signal()

    def __init__(self):
        super().__init__()
        self.at, self.seeks, self.loaded, self.paused, self.stopped = 0.0, [], None, 0, False

    def load(self, path, duration):
        self.loaded = path

    def seek(self, seconds):
        self.seeks.append(seconds)
        self.at = seconds

    def position(self):
        return self.at

    def pause(self):
        self.paused += 1

    def stop(self):
        self.stopped = True


@pytest.fixture
def session(tmp_path, sample_video):
    s = Session(replace(Settings.defaults(), language="pt", output=tmp_path))
    s.set_video(probe(sample_video()))
    s.nickname, s.region = "ALECRIM", Region(0, .1, .2, .2)
    s.set_seconds(3.0, 1.0)
    s.set_result(Result([kill(5), kill(15, False), kill(25)], True, [], []))
    return s


@pytest.fixture
def make(qtbot, session):
    windows = []

    def build(s=session):
        exported = []
        w = ReviewWindow(s, exported.append, FakePlayer())
        w.exported = exported
        qtbot.addWidget(w)
        w.show()
        windows.append(w)
        return w

    yield build
    for w in windows:
        w.reject()


def cell(w, row, column):
    return w.table.item(row, column).text()


def check(w, row):
    return w.table.item(row, module.CUT).checkState() == Qt.CheckState.Checked


def set_check(w, row, on):
    w.table.item(row, module.CUT).setCheckState(
        Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)


def test_rows(make, session):
    w = make()
    assert [check(w, r) for r in range(3)] == [True, False, True]
    assert cell(w, 0, module.TIME) == "0:00:05" and cell(w, 0, module.WHO) == "ALECRIM → MUSO5"
    assert "Confirmada" in cell(w, 0, module.SURE) and "97" in cell(w, 0, module.SURE)
    assert "Duvidosa" in cell(w, 1, module.SURE)
    assert w.table.cellWidget(0, module.BEFORE).value() == 3.0
    assert w.player.loaded == session.video.path and w.player.seeks == [2.0]


def test_marking(make, session):
    w = make()
    set_check(w, 1, True)
    assert session.items[1].selected and "3" in w.total.text()
    w.none_button.click()
    assert not any(i.selected for i in session.items) and not w.export_button.isEnabled()
    w.all_button.click()
    assert all(i.selected for i in session.items) and all(check(w, r) for r in range(3))
    assert w.export_button.isEnabled()


def test_editing_seconds(make, session, qtbot):
    w = make()
    qtbot.waitUntil(lambda: cell(w, 2, module.REAL) == "0:00:22", timeout=10000)
    assert cell(w, 0, module.REAL) == "0:00:02"
    assert "2 clipes" in w.total.text()
    w.table.cellWidget(2, module.BEFORE).setValue(18.0)  # encosta na primeira kill
    assert session.items[2].before == 18.0 and session.items[0].before == 3.0
    assert "2 clipes" in w.total.text()
    w.table.cellWidget(2, module.BEFORE).setValue(19.5)
    assert "1 clipe" in w.total.text() and "1 clipes" not in w.total.text()
    qtbot.waitUntil(lambda: cell(w, 2, module.REAL) == "0:00:04", timeout=10000)
    w.table.cellWidget(2, module.AFTER).setValue(0.5)
    assert session.items[2].after == 0.5


def test_real_start_failure_is_shown(make, qtbot, monkeypatch):
    def broken(info, cut):
        raise RuntimeError("x")
    monkeypatch.setattr(module, "real_start", broken)
    w = make()
    qtbot.waitUntil(lambda: all(cell(w, r, module.REAL) == "?" for r in range(3)), timeout=5000)


def test_selecting_moves_player(make):
    w = make()
    w.table.selectRow(2)
    assert w.player.seeks[-1] == 22.0
    w.table.selectRow(0)
    assert w.player.seeks[-1] == 2.0


def test_add_and_remove(make, session):
    w = make()
    w.player.at = 10.0
    w.add_button.click()
    assert [i.kill.time for i in session.items] == [5, 10, 15, 25]
    assert w.table.rowCount() == 4 and check(w, 1) and w.table.currentRow() == 1
    assert "mão" in cell(w, 1, module.SURE) and w.remove_button.isEnabled()
    w.table.selectRow(0)
    assert not w.remove_button.isEnabled()
    w.table.selectRow(1)
    w.remove_button.click()
    assert [i.kill.time for i in session.items] == [5, 15, 25] and w.table.rowCount() == 3


def test_rows_stay_bound_after_adding(make, session):
    w = make()
    w.player.at = 10.0
    w.add_button.click()
    w.table.cellWidget(3, module.BEFORE).setValue(7.0)
    set_check(w, 2, True)
    assert session.items[3].before == 7.0 and session.items[2].selected
    assert session.items[1].before == 3.0


def test_export_only_marked(make, session):
    w = make()
    set_check(w, 0, False)
    w.export_button.click()
    assert [i.kill.time for i in w.exported[0]] == [25] and w.player.paused


def test_unplayable_video(make):
    w = make()
    w.player.failed.emit()
    assert w.notice.isVisible() and w.notice.text()
    set_check(w, 1, True)
    assert w.session.items[1].selected


def test_saved_on_close(make, session):
    w = make()
    set_check(w, 1, True)
    w.close()
    again = Session.open(session.file(), session.settings)
    assert again.items[1].selected and w.player.stopped


def test_wheel_does_not_change_seconds(make, qtbot):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    w = make()
    spin = w.table.cellWidget(0, module.BEFORE)
    event = QWheelEvent(QPointF(3, 3), QPointF(3, 3), QPoint(0, 0), QPoint(0, 120),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(spin, event)
    assert spin.value() == 3.0


# --- player de verdade ---

def test_player_seeks_before_loading(qtbot, sample_video):
    p = Player()
    qtbot.addWidget(p)
    p.show()
    p.load(sample_video(), 30.0)
    p.seek(12.0)
    qtbot.waitUntil(lambda: abs(p.position() - 12.0) < .2, timeout=10000)
    p.seek(20.0)
    qtbot.waitUntil(lambda: abs(p.position() - 20.0) < .2, timeout=10000)
    p.stop()


def test_player_bad_file(qtbot, tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"nada" * 100)
    p = Player()
    qtbot.addWidget(p)
    with qtbot.waitSignal(p.failed, timeout=10000):
        p.load(bad, 10.0)
    p.stop()


# --- abrir análise anterior ---

@pytest.fixture
def window(qtbot, tmp_path):
    w = MainWindow(replace(Settings.defaults(), language="pt", output=tmp_path), tmp_path / "s.json",
                   lambda: None)
    w.errors, w.asked, w.exported = [], [], []
    w.show_error = w.errors.append
    w.show_result = lambda: w.asked.append(1)
    qtbot.addWidget(w)
    return w


def test_open_analysis(window, session):
    session.items[0].before = 9.0
    path = session.save()
    window.open_analysis(path)
    assert window.session.items == session.items and window.nickname.text() == "ALECRIM"
    assert window.result_button.isEnabled() and window.asked


def test_open_bad_analysis_keeps_current(window, session, tmp_path):
    window.open_analysis(session.save())
    current = window.session
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    window.open_analysis(bad)
    assert window.errors and window.session is current


def test_moved_video(window, session, tmp_path, sample_video):
    session.items[0].before = 9.0
    path = session.save()
    moved = tmp_path / "movida.mp4"
    session.video.path.rename(moved)
    small = tmp_path / "curta.mp4"
    from hadec.media import NO_WINDOW, find_tool
    import subprocess
    subprocess.run([str(find_tool("ffmpeg")), "-v", "error", "-t", "10", "-i", str(moved), "-c", "copy",
                    str(small)], check=True, creationflags=NO_WINDOW)
    answers = [small, moved]
    window.ask_video = lambda: answers.pop(0)
    window.open_analysis(path)
    assert len(window.errors) == 1 and window.session.video.path == moved
    assert window.session.items[0].before == 9.0 and len(window.session.items) == 3


def test_moved_video_give_up(window, session, tmp_path, monkeypatch):
    path = session.save()
    session.video.path.rename(tmp_path / "movida.mp4")
    window.ask_video = lambda: None
    window.open_analysis(path)
    assert len(window.session.items) == 3 and not window.analyze_button.isEnabled()

    class Never:
        def __init__(self, *a):
            raise AssertionError("não devia exportar nem revisar")

    monkeypatch.setattr("hadec.gui.main_window.ExportDialog", Never)
    monkeypatch.setattr("hadec.gui.main_window.ReviewWindow", Never)
    window.run_export(window.session.items)
    window.review()
    window.ask_video = lambda: tmp_path / "movida.mp4"
    assert window.ensure_video()



@pytest.fixture
def by_player(session):
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    session.set_result(Result([Kill(5.0, "ALECRIM", "PEDRA", True, 5, 97.0, "ALECRIM"),
                               Kill(15.0, "MUSO", "PEDRA", True, 5, 97.0, "MUSO")],
                              True, [], []))
    return session


def test_review_player_column(make, by_player):
    w = make(by_player)
    header = w.table.horizontalHeader()
    assert not w.table.isColumnHidden(module.PLAYER)
    assert header.logicalIndex(2) == module.PLAYER
    assert w.table.horizontalHeaderItem(module.PLAYER).text() == "Jogador"
    assert [cell(w, r, module.PLAYER) for r in range(2)] == ["ALECRIM", "MUSO"]


def test_review_add_asks_player(make, by_player):
    w = make(by_player)
    asked = []
    w.ask_player = lambda names: asked.append(names) or "MUSO"
    w.player.at = 10.0
    w.add_button.click()
    assert asked == [["ALECRIM", "MUSO"]]
    assert [(i.kill.time, i.kill.player) for i in by_player.items] == [
        (5.0, "ALECRIM"), (10.0, "MUSO"), (15.0, "MUSO")]
    assert cell(w, 1, module.PLAYER) == "MUSO"
    w.ask_player = lambda names: None
    w.player.at = 12.0
    w.add_button.click()
    assert len(by_player.items) == 3 and w.table.rowCount() == 3


def test_review_normal_has_no_player_column(make, session):
    w = make()
    assert w.table.isColumnHidden(module.PLAYER)
    w.ask_player = lambda names: pytest.fail("não deve perguntar")
    w.player.at = 10.0
    w.add_button.click()
    assert len(session.items) == 4
