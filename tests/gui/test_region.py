import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt

from hadec.feed import DEFAULT_IGNORED, FeedLine, classify
from hadec.gui.region_dialog import RegionDialog, RegionView
from hadec.matches import CODE, MatchArea
from hadec.media import probe
from hadec.models import Region, TextBox

IMAGE = np.zeros((1080, 1920, 3), np.uint8)
AREA = Region(0, .17, .25, .25)


def view(qtbot, w=960, h=540):
    v = RegionView()
    qtbot.addWidget(v)
    v.resize(w, h)
    v.show()
    v.set_image(IMAGE)
    return v


def drag(qtbot, v, a, b):
    qtbot.mousePress(v, Qt.MouseButton.LeftButton, pos=QPoint(*a))
    qtbot.mouseMove(v, QPoint(*b))
    qtbot.mouseRelease(v, Qt.MouseButton.LeftButton, pos=QPoint(*b))


def near(r, *values):
    assert (r.x, r.y, r.w, r.h) == pytest.approx(values, abs=.005)


def test_drag(qtbot):
    v = view(qtbot)
    with qtbot.waitSignal(v.changed):
        drag(qtbot, v, (1, 1), (480, 270))
    near(v.region(), 0, 0, .5, .5)


def test_drag_upwards(qtbot):
    v = view(qtbot)
    drag(qtbot, v, (480, 270), (240, 108))
    near(v.region(), .25, .2, .25, .3)


@pytest.mark.parametrize("size, a, b", [
    ((960, 740), (0, 100), (480, 370)),    # faixas em cima e embaixo
    ((1160, 540), (100, 0), (580, 270)),   # faixas dos lados
])
def test_letterbox(qtbot, size, a, b):
    v = view(qtbot, *size)
    drag(qtbot, v, a, b)
    near(v.region(), 0, 0, .5, .5)


def test_outside_is_limited(qtbot):
    v = view(qtbot)
    drag(qtbot, v, (480, 270), (2000, 2000))
    near(v.region(), .5, .5, .5, .5)


def test_small_area_is_refused(qtbot):
    v = view(qtbot)
    v.set_region(AREA)
    drag(qtbot, v, (100, 100), (110, 300))
    assert v.region() == AREA


def test_resize_keeps_area(qtbot):
    v = view(qtbot)
    v.set_region(AREA)
    v.resize(500, 400)
    assert v.region() == AREA


def test_no_image_no_drag(qtbot):
    v = RegionView()
    qtbot.addWidget(v)
    drag(qtbot, v, (0, 0), (50, 50))
    assert v.region() is None


def test_screen_scale(tmp_path):
    script = tmp_path / "s.py"
    script.write_text("""
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from hadec.gui.region_dialog import RegionView
app = QApplication([])
v = RegionView(); v.resize(640, 360); v.show(); v.set_image(np.zeros((1080, 1920, 3), np.uint8))
assert v.devicePixelRatioF() == 1.5
QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))
QTest.mouseMove(v, QPoint(320, 180))
QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=QPoint(320, 180))
r = v.region()
assert all(abs(a - b) < .005 for a, b in zip((r.x, r.y, r.w, r.h), (0, 0, .5, .5))), r
""", encoding="utf-8")
    env = os.environ | {"QT_SCALE_FACTOR": "1.5", "QT_QPA_PLATFORM": "offscreen"}
    r = subprocess.run([sys.executable, str(script)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("killer, target, kind", [
    ("ALECRIM", "MUSO", "kill"), ("MUSO", "ALECRIM", "death"),
    ("ALECRIM", "GUARDIÃO", "objective"), ("MUSO", "OUTRO", "other")])
def test_classify(killer, target, kind):
    assert classify(FeedLine(killer, target, 0), ["ALECRIM"], 80, DEFAULT_IGNORED) == kind


class FakeReader:
    def __init__(self, error=None):
        self.error, self.shapes, self.thread = error, [], None

    def read(self, image):
        self.thread = threading.current_thread()
        if self.error:
            raise self.error
        self.shapes.append(image.shape)
        return [TextBox(t, x, y, 50, 10, 1.0) for t, x, y in
                [("ALECRIM", 0, 0), ("MUSO", 100, 0), ("MUSO", 0, 30), ("ALECRIM", 100, 30)]]


@pytest.fixture
def dialog(qtbot, sample_video):
    info = probe(sample_video())
    made = []

    def make(reader, region=AREA):
        d = RegionDialog(info, region, ["ALECRIM"], 80, DEFAULT_IGNORED, lambda: reader)
        qtbot.addWidget(d)
        d.show()
        made.append(d)
        qtbot.waitUntil(lambda: d.view.has_image(), timeout=10000)
        return d

    yield make
    for d in made:
        d.reject()


def test_test_button(qtbot, dialog):
    reader = FakeReader()
    d = dialog(reader)
    d.test_button.click()
    qtbot.waitUntil(lambda: d.lines.count() > 0, timeout=5000)
    lines = [d.lines.item(i).text() for i in range(d.lines.count())]
    assert any("ALECRIM → MUSO" in x and "kill" in x.casefold() for x in lines)
    assert any("MUSO → ALECRIM" in x and "morte" in x.casefold() for x in lines)
    assert reader.shapes == [(180, 320, 3)]
    assert reader.thread is not threading.main_thread()
    assert "ALECRIM" in d.texts.text() and not d.crop.pixmap().isNull()
    assert d.test_button.isEnabled()


def test_reader_error_is_text(qtbot, dialog):
    d = dialog(FakeReader(RuntimeError("leitor quebrado")))
    d.test_button.click()
    qtbot.waitUntil(lambda: "leitor quebrado" in d.status.text(), timeout=5000)
    assert d.isVisible() and d.test_button.isEnabled()


def test_selected(qtbot, dialog):
    d = dialog(FakeReader())
    assert d.selected() is None
    d.accept()
    assert d.selected() == AREA


def test_suggestion_must_be_accepted(qtbot, dialog):
    d = dialog(FakeReader(), None)
    assert d.view.region() == AREA and d.selected() is None
    d.reject()
    assert d.selected() is None


def test_change_time(qtbot, dialog):
    d = dialog(FakeReader())
    before = d.view.image().copy()
    d.time.setValue(20)
    qtbot.waitUntil(lambda: not np.array_equal(d.view.image(), before), timeout=10000)


def test_close_while_loading(qtbot, dialog):
    d = dialog(FakeReader())
    d.time.setValue(10)
    d.reject()
    assert not d.isVisible()


class TextReader:
    def __init__(self, text):
        self.text = text

    def read(self, image):
        return [TextBox(self.text, 0, 0, 50, 10, 1.0)] if self.text else []


@pytest.fixture
def match_dialog(qtbot, sample_video):
    info = probe(sample_video())
    made = []

    def make(reader, match=None):
        d = RegionDialog(info, None, [], 80, [], lambda: reader, match=match, for_match=True)
        qtbot.addWidget(d)
        d.show()
        made.append(d)
        qtbot.waitUntil(lambda: d.view.has_image(), timeout=10000)
        return d

    yield make
    for d in made:
        d.reject()


def test_match_dialog_recommends_the_clock(qtbot, match_dialog):
    d = match_dialog(TextReader("15:17"))
    assert d.clock_option.isChecked() and not d.code_option.isChecked()
    assert "recomendado" in d.clock_option.text().casefold()
    assert not d.lines.isVisible()


def test_match_dialog_reads_the_clock(qtbot, match_dialog):
    d = match_dialog(TextReader("I5:l7"))
    d.test_button.click()
    qtbot.waitUntil(lambda: "15:17" in d.status.text(), timeout=5000)


def test_match_dialog_reads_the_code(qtbot, match_dialog):
    d = match_dialog(TextReader("PARTIDA: 1977254"))
    d.code_option.setChecked(True)
    d.test_button.click()
    qtbot.waitUntil(lambda: "1977254" in d.status.text(), timeout=5000)


def test_match_dialog_says_when_nothing_was_read(qtbot, match_dialog):
    d = match_dialog(TextReader("ALMAS"))
    d.test_button.click()
    qtbot.waitUntil(lambda: "não li um relógio" in d.status.text().casefold(), timeout=5000)


def test_match_dialog_returns_kind_and_area(qtbot, match_dialog):
    area = MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))
    d = match_dialog(TextReader(""), area)
    assert d.code_option.isChecked()
    assert d.selected_match() is None
    d.accept()
    assert d.selected_match() == area
