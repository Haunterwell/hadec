from dataclasses import fields, replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QDialog

from hadec import i18n
from hadec import settings as store
from hadec.gui.main_window import MainWindow
from hadec.gui.settings_dialog import SettingsDialog
from hadec.models import Region
from hadec.settings import Profile, Settings

P1 = Profile("A", "NA", ["x"], 90.0, Region(0, 0, .5, .5), 1.0, 2.0)
P2 = Profile("B", "NB", [], 80.0, None, 8.0, 4.0)
CUSTOM = Settings(Path("C:/saida"), True, 2.5, 3.5, False, "both", 4.0, 75.0,
                  ["GUARDIÃO", "ANDADOR"], "{n} {vitima}", "en", [P1, P2], "A")


@pytest.fixture
def make(qtbot):
    def build(settings=CUSTOM):
        d = SettingsDialog(settings)
        d.answers, d.names, d.errors = [True], [], []
        d.ask = lambda text: d.answers.pop(0)
        d.ask_text = lambda title, label, text: d.names.pop(0)
        d.show_error = d.errors.append
        qtbot.addWidget(d)
        d.show()
        return d
    return build


def test_round_trip(make):
    assert make().value() == CUSTOM
    defaults = replace(Settings.defaults(), language="pt")
    assert make(defaults).value() == defaults


def test_every_field_is_editable(make, tmp_path):
    d = make()
    d.set_output(tmp_path)
    d.subfolder.setChecked(False)
    d.before.setValue(1)
    d.after.setValue(1.5)
    d.merge.setChecked(True)
    d.mode.setCurrentIndex(d.mode.findData("joined"))
    d.ocr.setCurrentIndex(d.ocr.findData("gpu"))
    d.fps.setValue(3)
    d.tolerance.setValue(85)
    d.ignored.setPlainText("UM\n\n  DOIS  \n")
    d.pattern.setText("{n}")
    d.language.setCurrentIndex(d.language.findData("pt"))
    v = d.value()
    assert v == Settings(tmp_path, False, 1.0, 1.5, True, "joined", 3.0, 85.0,
                         ["UM", "DOIS"], "{n}", "pt", [P1, P2], "A", ocr="gpu")
    changed = {f.name for f in fields(Settings) if getattr(v, f.name) != getattr(CUSTOM, f.name)}
    assert changed == {f.name for f in fields(Settings)} - {"profiles", "last_profile", "last",
                                                         "whole_match"}  # janela principal


def test_invalid_pattern_blocks(make):
    d = make()
    for bad in ("{jogador}", "{n}{x}", "{n", ""):
        d.pattern.setText(bad)
        assert not d.ok_button.isEnabled() and d.pattern_error.isVisible()
    d.pattern.setText("{n}_{tempo}")
    assert d.ok_button.isEnabled() and not d.pattern_error.isVisible()


def test_restore_defaults(make):
    d = make()
    d.answers = [False]
    d.restore_button.click()
    assert d.value() == CUSTOM
    d.answers = [True]
    d.restore_button.click()
    v = d.value()
    assert v == replace(Settings.defaults(), profiles=[P1, P2], last_profile="A")


def names(d):
    return [p.name for p in d.value().profiles]


def test_new_profile(make):
    d = make()
    d.names = ["  C  "]
    d.profiles.setCurrentRow(-1)
    d.new_button.click()
    assert names(d) == ["A", "B", "C"] and d.value().profiles[2].nickname == ""
    d.names = ["A"]  # nome repetido ganha número
    d.new_button.click()
    assert names(d)[-1] == "A (2)"
    d.names = [None]
    d.new_button.click()
    assert len(names(d)) == 4


def test_rename_profile(make):
    d = make()
    d.profiles.setCurrentRow(0)
    d.names = ["Z"]
    d.rename_button.click()
    v = d.value()
    assert names(d) == ["Z", "B"] and v.last_profile == "Z" and v.profiles[0].nickname == "NA"
    d.names = ["B"]
    d.rename_button.click()
    assert names(d) == ["B (2)", "B"]


def test_delete_profile(make):
    d = make()
    d.profiles.setCurrentRow(0)
    d.answers = [False]
    d.delete_button.click()
    assert names(d) == ["A", "B"]
    d.answers = [True]
    d.delete_button.click()
    assert names(d) == ["B"] and d.value().last_profile is None


def test_buttons_need_selection(make):
    d = make()
    d.profiles.setCurrentRow(-1)
    assert not d.rename_button.isEnabled() and not d.delete_button.isEnabled()


def test_export_and_import(make, tmp_path):
    d = make()
    path = tmp_path / "p.json"
    d.ask_save = lambda: path
    d.export_button.click()
    d.ask_open = lambda: path
    d.import_button.click()
    assert names(d) == ["A", "B", "A (2)", "B (2)"]
    path.write_text("{}", encoding="utf-8")
    d.import_button.click()
    assert len(names(d)) == 4 and d.errors
    d.ask_open = lambda: None
    d.import_button.click()
    assert len(d.errors) == 1


def test_export_failure_is_shown(make, tmp_path):
    d = make()
    d.ask_save = lambda: tmp_path  # uma pasta
    d.export_button.click()
    assert d.errors


# --- janela principal ---

@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    w = MainWindow(replace(Settings.defaults(), language="pt", output=tmp_path, profiles=[P1, P2]),
                   tmp_path / "s.json", lambda: None)
    w.show_error = lambda text: None
    qtbot.addWidget(w)
    w.next = None

    class Fake:
        def __init__(self, settings, parent=None):
            self.settings = settings

        def exec(self):
            return QDialog.DialogCode.Accepted if w.next else QDialog.DialogCode.Rejected

        def value(self):
            return w.next

        def deleteLater(self):
            pass

    monkeypatch.setattr("hadec.gui.main_window.SettingsDialog", Fake)
    return w


def test_cancel_changes_nothing(window):
    before = window.session.settings
    window.open_settings()
    assert window.session.settings is before


def test_language_changes_at_once(window):
    window.nickname.setText("FICA")
    window.next = replace(window.session.settings, language="en")
    window.open_settings()
    assert i18n.tr("main.analyze") == "Analyze" == window.analyze_button.text()
    assert window.nickname.text() == "FICA"
    assert store.load(window.settings_path)[0].language == "en"


def test_new_defaults_reach_the_screen(window):
    window.next = replace(window.session.settings, before=1.0, after=0.5, tolerance=70.0, mode="both",
                          ignored=["X"])
    window.open_settings()
    assert (window.before.value(), window.after.value(), window.tolerance.value()) == (1, .5, 70)
    assert window.mode.currentData() == "both"


def test_defaults_do_not_override_profile(window):
    window.profile.setCurrentIndex(window.profile.findData("A"))
    window.next = replace(window.session.settings, before=33.0)
    window.open_settings()
    assert window.before.value() == 1.0


def test_unchanged_defaults_keep_screen_tolerance(window):
    window.tolerance.setValue(66)
    window.next = replace(window.session.settings, mode="both")
    window.open_settings()
    assert window.tolerance.value() == 66


def test_deleted_profile(window):
    window.profile.setCurrentIndex(window.profile.findData("A"))
    window.next = replace(window.session.settings, profiles=[P2], last_profile=None)
    window.open_settings()
    assert window.profile.currentData() is None and window.nickname.text() == "NA"


def test_text_reading_device(qtbot):
    d = SettingsDialog(Settings(language="pt", ocr="gpu"))
    qtbot.addWidget(d)
    assert d.ocr.currentData() == "gpu" and d.value().ocr == "gpu"
    d.ocr.setCurrentIndex(0)
    assert d.value().ocr == "cpu"


def test_whole_match_is_kept(make):
    assert make(replace(CUSTOM, whole_match=True)).value().whole_match is True


def test_settings_use_switches(make):
    from hadec.gui.widgets import Switch
    d = make()
    assert isinstance(d.subfolder, Switch) and isinstance(d.merge, Switch)
