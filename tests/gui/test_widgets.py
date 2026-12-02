import pytest

from PySide6.QtCore import QPoint, Qt

from hadec.gui.widgets import Switch, TimeSpin, clock


@pytest.mark.parametrize("seconds, text", [(0, "0:00:00"), (2580, "0:43:00"), (90000, "25:00:00"),
                                           (59.96, "0:01:00"), (30.4, "0:00:30.4")])
def test_clock(seconds, text):
    assert clock(seconds) == text


@pytest.mark.parametrize("text, value", [("43:00", 2580), ("1:00:05", 3605), ("7", 7),
                                         ("0:00:30.4", 30.4)])
def test_typed(qtbot, text, value):
    t = TimeSpin(10000)
    qtbot.addWidget(t)
    t.lineEdit().setText(text)
    t.interpretText()
    assert t.value() == pytest.approx(value)


def test_bad_text_keeps_value(qtbot):
    t = TimeSpin(100)
    qtbot.addWidget(t)
    t.setValue(50)
    t.lineEdit().setText("1:2:3:4")
    t.interpretText()
    assert t.value() == 50
    t.lineEdit().setText("5:00")  # além do fim
    t.interpretText()
    assert t.value() <= 100


def test_wheel_does_not_give_focus(qtbot):
    from PySide6.QtCore import Qt

    from hadec.gui.widgets import CalmCombo, CalmSpin
    for make in (CalmCombo, CalmSpin, TimeSpin):
        w = make()
        qtbot.addWidget(w)
        assert w.focusPolicy() == Qt.FocusPolicy.StrongFocus


def test_switch_toggles_on_click(qtbot):
    s = Switch("Separar por partida")
    qtbot.addWidget(s)
    s.show()
    qtbot.mouseClick(s, Qt.MouseButton.LeftButton, pos=s.rect().center())
    assert s.isChecked()
    assert s.sizeHint().width() >= 30 + 8


def test_switch_click_on_the_pill_toggles(qtbot):
    s = Switch("Juntar kills próximas")
    qtbot.addWidget(s)
    s.show()
    qtbot.mouseClick(s, Qt.MouseButton.LeftButton, pos=QPoint(8, s.height() // 2))
    assert s.isChecked() and s.text() == "Juntar kills próximas"


def test_switch_paints_both_states(qtbot):
    s = Switch("X")
    qtbot.addWidget(s)
    s.resize(s.sizeHint())
    off = s.grab().toImage()
    s.setChecked(True)
    on = s.grab().toImage()
    assert off != on
