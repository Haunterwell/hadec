import shutil
import threading
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QDesktopServices

from hadec.analyze import Result
from hadec.export import ExportReport, export
from hadec.gui.main_window import MainWindow
from hadec.gui.result_dialog import ExportDialog, ResultDialog, no_kills_text
from hadec.matches import CODE, MatchArea
from hadec.media import MediaError, probe
from hadec.models import Kill, Notice, Region
from hadec.session import Session
from hadec.settings import Settings


def kill(t, ok=True):
    return Kill(float(t), "ALECRIM", "MUSO", ok, 5, 100.0)


@pytest.fixture
def session(tmp_path, sample_video):
    out = tmp_path / "saida"
    out.mkdir()
    s = Session(replace(Settings.defaults(), language="pt", output=out))
    s.set_video(probe(sample_video()))
    s.nickname, s.region = "ALECRIM", Region(0, .1, .2, .2)
    s.set_result(Result([kill(5), kill(15, False), kill(25)], True, [], []))
    s.set_seconds(1.0, 1.0)
    return s


def result_dialog(qtbot, s, kills=None, completed=True, warnings=()):
    if kills is not None:
        s.set_result(Result(kills, completed, list(warnings), []))
    d = ResultDialog(s)
    qtbot.addWidget(d)
    d.show()
    return d


def test_question(qtbot, session):
    kills = [kill(i * 2) for i in range(12)] + [kill(26, False), kill(28, False)]
    d = result_dialog(qtbot, session, kills)
    assert d.all_button.text() == "Cortar todas (14)"
    assert d.confirmed_button.text() == "Só confirmadas (12)" and d.confirmed_button.isVisible()
    assert "ALECRIM fez 14 kills: 12 confirmadas e 2 duvidosas" in d.text.text()
    assert "Deseja cortar todas?" in d.text.text() and "parcial" not in d.text.text()


@pytest.mark.parametrize("kills", [[kill(1)], [kill(1, False)]])
def test_second_button_only_when_mixed(qtbot, session, kills):
    assert not result_dialog(qtbot, session, kills).confirmed_button.isVisible()


def test_partial_and_warnings(qtbot, session):
    d = result_dialog(qtbot, session, [kill(1)], False, [Notice("ocr_no_gpu", "m", {})])
    assert "parcial" in d.text.text().casefold() and "placa de vídeo" in d.warnings.text()


@pytest.mark.parametrize("button, choice", [("all_button", "all"), ("confirmed_button", "confirmed"),
                                            ("review_button", "review"), ("later_button", "later")])
def test_choices(qtbot, session, button, choice):
    d = result_dialog(qtbot, session)
    getattr(d, button).click()
    assert d.choice == choice and not d.isVisible()


def test_closing_is_later(qtbot, session):
    d = result_dialog(qtbot, session)
    d.close()
    assert d.choice == "later"


def test_no_kills_text():
    r = Result([], True, [], ["OUTRO", "MAIS UM"])
    text = no_kills_text(r)
    assert "Testar" in text and "OUTRO" in text and "MAIS UM" in text
    assert "parcial" in no_kills_text(replace(r, completed=False)).casefold()


# --- exportação ---

class Fake:
    def __init__(self, report=None, errors=()):
        self.report, self.errors, self.calls = report or ExportReport(), list(errors), []
        self.go = threading.Event()
        self.go.set()

    def __call__(self, info, cuts, player, folder, clips, joined, progress, cancelled, pattern):
        self.calls.append((cuts, player, Path(folder), clips, joined, pattern))
        if self.errors:
            raise self.errors.pop(0)
        progress(.5)
        while not self.go.wait(.01):
            if cancelled():
                break
        return self.report


def run(qtbot, session, fake, items=None, folder=None, wait=True):
    d = ExportDialog(session, session.items if items is None else items, export=fake)
    qtbot.addWidget(d)
    d.choose_folder = lambda: folder
    d.ask = lambda text: True
    d.show()
    d.start()
    if wait:
        qtbot.waitUntil(lambda: not d.running(), timeout=15000)
    return d


def test_exports_for_real(qtbot, session):
    d = run(qtbot, session, export, session.select("all"))
    names = sorted(p.name for p in session.settings.output.iterdir())
    assert names == ["ALECRIM_01_00h00m05s_MUSO.mp4", "ALECRIM_02_00h00m15s_MUSO.mp4",
                     "ALECRIM_03_00h00m25s_MUSO.mp4"]
    assert "3" in d.text.text() and d.folder_button.isEnabled()
    assert not (session.settings.output / "minha vod").exists()


def test_arguments(qtbot, session):
    session.settings = replace(session.settings, mode="both", subfolder=True, pattern="{n}")
    fake = Fake()
    run(qtbot, session, fake, session.select("confirmed"))
    cuts, player, folder, clips, joined, pattern = fake.calls[0]
    assert [c.kills[0].time for c in cuts] == [5, 25] and player == "ALECRIM"
    assert folder == session.settings.output / "vod" and folder.is_dir()
    assert clips and joined and pattern == "{n}"


def test_removed_folder_asks_another(qtbot, session, tmp_path):
    other = tmp_path / "outra"
    other.mkdir()
    shutil.rmtree(session.settings.output)
    fake = Fake()
    run(qtbot, session, fake, folder=other)
    assert fake.calls[0][2] == other and session.settings.output == other
    assert len(session.items) == 3


def test_folder_removed_during_export_asks_another(qtbot, session, tmp_path):
    other = tmp_path / "outra"
    other.mkdir()
    fake = Fake(errors=[MediaError("x", "no_folder", folder="x")])
    d = ExportDialog(session, session.items, export=fake)
    qtbot.addWidget(d)
    d.choose_folder = lambda: other
    d.start()
    qtbot.waitUntil(lambda: len(fake.calls) == 2 and not d.running(), timeout=5000)
    assert fake.calls[1][2] == other


def test_no_folder_chosen_keeps_result(qtbot, session):
    shutil.rmtree(session.settings.output)
    fake = Fake()
    d = run(qtbot, session, fake)
    assert not fake.calls and not d.isVisible() and len(session.items) == 3


def test_chosen_folder_must_be_writable(qtbot, session, tmp_path, monkeypatch):
    shutil.rmtree(session.settings.output)
    answers = [tmp_path / "naoexiste", tmp_path]
    d = ExportDialog(session, session.items, export=(fake := Fake()))
    qtbot.addWidget(d)
    d.choose_folder = lambda: answers.pop(0)
    d.start()
    qtbot.waitUntil(lambda: bool(fake.calls) and not d.running(), timeout=5000)
    assert fake.calls[0][2] == tmp_path and not answers


def test_failures_and_warnings(qtbot, session):
    report = ExportReport([Path("a.mp4")], [("b.mp4", Notice("output_mismatch", "m", {}))],
                          [Notice("not_16_9", "m", {"size": "640x480"})])
    d = run(qtbot, session, Fake(report))
    text = d.details.toPlainText()
    assert "b.mp4" in text and "não passou na conferência" in text and "640x480" in text
    assert "1" in d.text.text()


def test_error_is_shown(qtbot, session):
    d = run(qtbot, session, Fake(errors=[MediaError("x", "disk_space")]))
    assert "Espaço" in d.details.toPlainText() and d.isVisible()


def test_open_folder(qtbot, session, monkeypatch):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()))
    d = run(qtbot, session, Fake(ExportReport([Path("a.mp4")])))
    d.folder_button.click()
    assert [Path(o) for o in opened] == [session.settings.output]


def test_cancel(qtbot, session):
    fake = Fake(ExportReport([Path("a.mp4")]))
    fake.go.clear()
    d = run(qtbot, session, fake, wait=False)
    qtbot.waitUntil(lambda: d.progress.value() == 500, timeout=5000)
    d.cancel_button.click()
    qtbot.waitUntil(lambda: not d.running(), timeout=5000)
    assert "cancelada" in d.text.text().casefold() and d.isVisible()


def test_closing_while_running(qtbot, session):
    fake = Fake()
    fake.go.clear()
    d = run(qtbot, session, fake, wait=False)
    d.ask = lambda text: False
    d.close()
    assert d.isVisible() and d.running()
    d.ask = lambda text: True
    d.close()
    qtbot.waitUntil(lambda: not d.isVisible(), timeout=5000)
    assert not d.running()


# --- janela principal ---

@pytest.fixture
def window(qtbot, session, tmp_path):
    w = MainWindow(session.settings, tmp_path / "s.json", lambda: None)
    w.session = session
    w.load()
    w.infos, w.exported, w.reviewed = [], [], []
    w.ask = lambda text: w.infos.append(text)
    w.run_export = w.exported.append
    w.review = lambda: w.reviewed.append(1)
    qtbot.addWidget(w)
    return w


@pytest.mark.parametrize("choice, count", [("all", 3), ("confirmed", 2)])
def test_choice_exports(window, choice, count):
    window.ask_cut = lambda: choice
    window.show_result()
    assert len(window.exported[0]) == count


def test_later_and_review(window):
    window.ask_cut = lambda: "later"
    window.show_result()
    assert not window.exported and len(window.session.items) == 3
    window.ask_cut = lambda: "review"
    window.show_result()
    assert window.reviewed and not window.exported


def test_no_kills_does_not_ask(window):
    asked = []
    window.ask_cut = lambda: asked.append(1)
    window.session.set_result(Result([], True, [Notice("damaged", "m", {"name": "vod.mp4"})], ["X9"]))
    window.show_result()
    assert not asked and not window.exported
    assert "X9" in window.infos[0] and "corrompida" in window.infos[0]


def test_folder_change_during_export_reaches_window(window, qtbot, tmp_path, monkeypatch):
    other = tmp_path / "outra"
    other.mkdir()

    class FakeDialog:
        def __init__(self, session, items, parent=None, reader=None):
            session.settings = replace(session.settings, output=other)

        def start(self):
            pass

        def deleteLater(self):
            pass

        def exec(self):
            return 1

    monkeypatch.setattr("hadec.gui.main_window.ExportDialog", FakeDialog)
    MainWindow.run_export(window, window.session.items)
    assert window.output.text() == str(other)


def test_giving_up_folder_does_not_open_dialog(window, monkeypatch):
    class FakeDialog:
        def __init__(self, session, items, parent=None, reader=None):
            pass

        def start(self):
            return False

        def deleteLater(self):
            pass

        def exec(self):
            raise AssertionError("não devia abrir")

    monkeypatch.setattr("hadec.gui.main_window.ExportDialog", FakeDialog)
    MainWindow.run_export(window, window.session.items)


def test_seconds_changed_after_analysis_are_used(window):
    window.session.settings = replace(window.session.settings, merge=False)
    window.before.setValue(2.5)
    assert all(i.before == 2.5 for i in window.session.items)


class FakeMatches:
    def __init__(self):
        self.calls = []

    def __call__(self, info, jobs, player, folder, clips, joined, whole, margin, progress, cancelled,
                 pattern, day=None, language="pt"):  # a mesma assinatura de export_matches
        assert day is None or not isinstance(day, str)
        self.calls.append((jobs, Path(folder), clips, joined, whole, margin, language))
        progress(1.0)
        return ExportReport([Path("a.mp4")], matches=len(jobs))


def run_split(qtbot, session, look, matches, plain=None):
    session.split = True
    session.match_area = MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))
    session.settings = replace(session.settings, whole_match=True)
    d = ExportDialog(session, session.items, export=plain or Fake(), export_matches=matches,
                     look=look)
    qtbot.addWidget(d)
    d.ask = lambda text: True
    d.show()
    d.start()
    qtbot.waitUntil(lambda: not d.running(), timeout=15000)
    return d


def test_split_export_uses_matches(qtbot, session):
    matches = FakeMatches()
    d = run_split(qtbot, session, lambda t: "1977254" if t < 10 else "1980001", matches)
    jobs, folder, clips, joined, whole, margin, language = matches.calls[0]
    assert [j.match.number for j in jobs] == [1, 2]
    assert [[c.kills[0].time for c in j.cuts] for j in jobs] == [[5.0], [15.0, 25.0]]
    assert (folder, clips, joined, whole, margin, language) == (
        session.settings.output, True, False, True, (1.0, 1.0), "pt")
    assert "2 partidas" in d.text.text()


def test_split_without_matches_exports_flat_with_warning(qtbot, session):
    matches, plain = FakeMatches(), Fake()
    d = run_split(qtbot, session, lambda t: None, matches, plain)
    assert not matches.calls and len(plain.calls) == 1
    assert "não achei o relógio" in d.details.toPlainText().casefold()


def test_cancel_while_splitting_writes_nothing(qtbot, session):
    matches, plain, started = FakeMatches(), Fake(), threading.Event()
    hold = threading.Event()

    def look(t):
        started.set()
        hold.wait(5)
        return None

    session.split = True
    session.match_area = MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))
    d = ExportDialog(session, session.items, export=plain, export_matches=matches, look=look)
    qtbot.addWidget(d)
    d.ask = lambda text: True
    d.show()
    d.start()
    assert "separando" in d.text.text().casefold()
    started.wait(5)
    d.cancel_button.click()
    hold.set()
    qtbot.waitUntil(lambda: not d.running(), timeout=15000)
    assert not matches.calls and not plain.calls


def test_export_dialog_uses_players(qtbot, session):
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    session.set_result(Result([Kill(5.0, "ALECRIM", "PEDRA", True, 5, 100.0, "ALECRIM"),
                               Kill(9.0, "MUSO", "PEDRA", True, 5, 100.0, "MUSO")], True, [], []))
    calls = []

    def players(info, by_player, folder, clips, joined, progress, cancelled, pattern):
        calls.append((by_player, Path(folder), clips, joined))
        progress(1.0)
        return ExportReport()

    d = ExportDialog(session, session.items, export=Fake(), export_players=players)
    qtbot.addWidget(d)
    d.choose_folder = lambda: None
    d.show()
    d.start()
    qtbot.waitUntil(lambda: not d.running(), timeout=5000)
    (by, folder, clips, joined), = calls
    assert {p: [c.kills[0].time for c in cs] for p, cs in by.items()} == {
        "ALECRIM": [5.0], "MUSO": [9.0]}
    assert folder == session.settings.output and clips and not joined
    assert d.folder_button.isEnabled()



@pytest.fixture
def by_player(session):
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    session.set_result(Result([Kill(5.0, "ALECRIM", "PEDRA", True, 5, 100.0, "ALECRIM"),
                               Kill(9.0, "ALECRIM", "PEDRA", True, 5, 100.0, "ALECRIM"),
                               Kill(40.0, "MUSO", "PEDRA", False, 5, 100.0, "MUSO")],
                              True, [], []))
    return session


def test_result_dialog_counts_players(qtbot, by_player):
    d = result_dialog(qtbot, by_player)
    assert "ALECRIM 2 kills, MUSO 1 (2 clipes)." in d.text.text()
    assert d.all_button.text() == "Cortar todas (3)"


def test_split_export_for_real(qtbot, session):
    # a exportação de verdade, sem imitação: os nomes das pastas levam a data de hoje
    from datetime import date

    from hadec.export import export_matches
    d = run_split(qtbot, session, lambda t: "1977254" if t < 10 else "1980001", export_matches)
    day = date.today().strftime("%d-%m-%Y")
    folders = sorted(p.name for p in session.settings.output.iterdir() if p.is_dir())
    assert folders == [f"Partida 1 - {day}", f"Partida 2 - {day}"], d.details.toPlainText()
