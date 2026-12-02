import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QComboBox, QScrollArea, QTabBar,
                               QWidget)

from hadec.gui import style


def luminance(color):
    values = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in values]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + .05) / (y + .05)


@pytest.mark.parametrize("text", ["TEXT", "MUTED", "GOOD", "WARN", "BAD", "ACCENT"])
@pytest.mark.parametrize("back", ["DEEP", "BACK", "PANEL", "FIELD", "SELECTED"])
def test_text_contrast(text, back):
    assert contrast(getattr(style, text), getattr(style, back)) >= 4.5


def test_other_contrasts():
    assert contrast(style.ON_ACCENT, style.ACCENT) >= 4.5
    assert contrast(style.ON_ACCENT, style.ACCENT_HOVER) >= 4.5
    assert contrast(style.DISABLED, style.PANEL) >= 4.5
    assert contrast(style.ACCENT, style.FIELD) >= 3  # foco
    assert contrast(style.BORDER, style.BACK) >= 3   # contorno dos campos


def test_sheet_uses_only_palette():
    colors = {v for v in vars(style).values() if isinstance(v, str) and v.startswith("#")}
    assert set(re.findall(r"#[0-9a-f]{6,8}\b", style.SHEET)) <= colors


def test_apply(qapp):
    old = qapp.styleSheet()
    style.apply(qapp)
    assert qapp.palette().window().color().name() == style.BACK
    qapp.setStyleSheet(old)


def test_fields_have_accessible_names(qtbot, tmp_path, sample_video):
    from dataclasses import replace

    from hadec.analyze import Result
    from hadec.gui.main_window import MainWindow
    from hadec.gui.result_dialog import ExportDialog
    from hadec.gui.review import ReviewWindow
    from hadec.gui.settings_dialog import SettingsDialog
    from hadec.media import probe
    from hadec.models import Kill, Region
    from hadec.session import Session
    from hadec.settings import Settings
    settings = replace(Settings.defaults(), language="pt", output=tmp_path)
    s = Session(settings)
    s.set_video(probe(sample_video()))
    s.nickname, s.region = "F", Region(0, 0, .5, .5)
    s.set_result(Result([Kill(5.0, "F", "X", True, 3, 99.0)], True, [], []))
    review = ReviewWindow(s, lambda items: None)
    main = MainWindow(settings, tmp_path / "s.json", lambda: None)
    main.open_video(s.video.path)
    main.split.setChecked(True)
    windows = [main, MainWindow(settings, tmp_path / "e.json", lambda: None), SettingsDialog(settings),
               ExportDialog(s, s.items), review]
    missing = []
    for w in windows:
        qtbot.addWidget(w)
        for child in w.findChildren(QWidget):
            tab = child.focusPolicy() & Qt.FocusPolicy.TabFocus and child.isEnabledTo(w)
            inner = isinstance(child.parent(), (QAbstractSpinBox, QComboBox, QAbstractItemView))
            if not tab or inner or not child.isVisibleTo(w) or child.isWindow():
                continue
            if isinstance(child, (QScrollArea, QTabBar)):
                continue
            name = QAccessible.queryAccessibleInterface(child).text(QAccessible.Text.Name)
            if not name.strip():
                missing.append((type(w).__name__, type(child).__name__))
    review.reject()
    assert not missing


def test_problems_are_not_shown_by_color_only(qtbot, tmp_path):
    from hadec.gui.main_window import MainWindow
    from hadec.settings import Settings
    w = MainWindow(Settings(language="pt"), tmp_path / "s.json", lambda: None)
    qtbot.addWidget(w)
    assert w.problems.text()


def test_sheet_has_cards_and_rounder_fields():
    assert "QFrame#card" in style.SHEET and "border-radius: 12px" in style.SHEET
    assert "border-radius: 8px" in style.SHEET
    assert 'QLabel[section="true"]' in style.SHEET


def test_font_family_falls_back(monkeypatch):
    monkeypatch.setattr(style.QFontDatabase, "hasFamily", staticmethod(lambda name: False))
    assert style.font_family() == "Segoe UI"
    monkeypatch.setattr(style.QFontDatabase, "hasFamily", staticmethod(lambda name: True))
    assert style.font_family() == "Segoe UI Variable"


def test_dialogs_use_cards(qtbot, tmp_path, sample_video):
    from dataclasses import replace

    from PySide6.QtWidgets import QFrame

    from hadec.analyze import Result
    from hadec.gui.result_dialog import ExportDialog, ResultDialog
    from hadec.gui.review import ReviewWindow
    from hadec.media import probe
    from hadec.models import Kill, Region
    from hadec.session import Session
    from hadec.settings import Settings
    s = Session(replace(Settings.defaults(), language="pt", output=tmp_path))
    s.set_video(probe(sample_video()))
    s.nickname, s.region = "F", Region(0, 0, .5, .5)
    s.set_result(Result([Kill(5.0, "F", "X", True, 3, 99.0)], True, [], []))
    review = ReviewWindow(s, lambda items: None)
    for d in (ResultDialog(s), ExportDialog(s, s.items), review):
        qtbot.addWidget(d)
        assert [f for f in d.findChildren(QFrame) if f.objectName() == "card"], type(d).__name__
    review.reject()
