import os
import subprocess
import sys
import threading
import time

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt

from hadec.gui import style, worker
from hadec.feed import DEFAULT_IGNORED
from hadec.frames import grab_frame
from hadec.i18n import tr
from hadec.gui.preview import MATCH_SUGGESTION, SUGGESTION, PreviewPanel, RegionView
from hadec.matches import CLOCK, CODE, MatchArea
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
from hadec.gui.preview import RegionView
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


def test_passive_region_is_not_edited_by_drag(qtbot):
    v = view(qtbot)
    v.set_passive(Region(.4, 0, .2, .1), style.GOOD, "Relógio")
    drag(qtbot, v, (1, 1), (480, 270))
    near(v.region(), 0, 0, .5, .5)
    assert v.passive() == (Region(.4, 0, .2, .1), style.GOOD, "Relógio")


def test_styles_change_the_picture(qtbot):
    v = view(qtbot)
    v.set_region(AREA)
    plain = v.grab().toImage()
    v.set_active_style(style.GOOD, "Relógio")
    assert v.grab().toImage() != plain


def test_clear_image(qtbot):
    v = view(qtbot)
    v.clear_image()
    assert not v.has_image() and v.image() is None


# --- painel de prévia ---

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


class TextReader:
    def __init__(self, text):
        self.text = text

    def read(self, image):
        return [TextBox(self.text, 0, 0, 50, 10, 1.0)] if self.text else []


CLOCK_AREA = MatchArea(CLOCK, Region(.4, 0, .2, .1))


def panel(qtbot, reader=None):
    p = PreviewPanel(lambda: reader)
    qtbot.addWidget(p)
    p.set_reading(["ALECRIM"], 80, list(DEFAULT_IGNORED))
    p.resize(900, 620)
    p.show()
    return p


def loaded(qtbot, sample_video, reader=None, region=AREA, match=None, split=False):
    p = panel(qtbot, reader)
    p.set_areas(region, match, split)
    p.set_video(probe(sample_video()))
    qtbot.waitUntil(lambda: p.view.has_image() and p.test_button.isEnabled(), timeout=10000)
    return p


def test_empty_preview_asks_for_a_video(qtbot):
    p = panel(qtbot)
    p.set_video(None)
    assert p.choose_button.isVisible() and not p.change_button.isVisible()
    with qtbot.waitSignal(p.choose_video):
        p.choose_button.click()
    assert not p.view.has_image() and not p.test_button.isEnabled()


def test_loads_middle_frame_without_blocking(qtbot, sample_video):
    p = panel(qtbot)
    p.set_video(probe(sample_video()))
    assert not p.view.has_image()  # não esperou o quadro
    qtbot.waitUntil(p.view.has_image, timeout=10000)
    assert p.current_time() == pytest.approx(15, abs=0.6)
    assert "vod.mp4" in p.video_label.text() and "1280×720 · 30 fps · 0:00:30" in p.video_label.text()
    assert p.change_button.isVisible() and not p.choose_button.isVisible()


def test_video_can_be_removed(qtbot, sample_video):
    p = loaded(qtbot, sample_video)
    p.set_video(None)
    assert not p.view.has_image() and not p.test_button.isEnabled()
    assert p.choose_button.isVisible()


def test_fast_scrub_shows_only_last_frame(qtbot, sample_video):
    info = probe(sample_video())
    p = loaded(qtbot, sample_video)
    shown = []
    original = p.view.set_image
    p.view.set_image = lambda image: (shown.append(image), original(image))
    for t in (3, 7, 11, 19, 23):
        p.time.setValue(t)
    want = grab_frame(info, 23)
    qtbot.waitUntil(lambda: len(shown) > 0, timeout=10000)
    qtbot.wait(600)
    assert len(shown) == 1 and np.array_equal(p.view.image(), want)
    assert p.current_time() == 23


def test_suggestion_is_shown_but_not_emitted(qtbot, sample_video):
    p = panel(qtbot, FakeReader())
    with qtbot.assertNotEmitted(p.region_changed):
        p.set_areas(None, None, False)
        p.set_video(probe(sample_video()))
        qtbot.waitUntil(p.test_button.isEnabled, timeout=10000)
    assert p.view.region() == SUGGESTION and p.view.dashed()
    p.test_button.click()  # testar vale sobre a sugestão
    qtbot.waitUntil(lambda: p.lines.count() > 0, timeout=5000)


def test_drag_on_killfeed_emits_region(qtbot, sample_video):
    p = loaded(qtbot, sample_video, region=None)
    with qtbot.waitSignal(p.region_changed) as got:
        drag(qtbot, p.view, (20, 20), (300, 200))
    assert isinstance(got.args[0], Region) and got.args[0] == p.view.region()
    assert not p.view.dashed()


def test_clock_only_with_split(qtbot, sample_video):
    p = loaded(qtbot, sample_video)
    p.set_areas(AREA, CLOCK_AREA, split=False)
    assert not p.clock_option.isVisible() and p.view.passive()[0] is None
    p.set_areas(AREA, CLOCK_AREA, split=True)
    assert p.clock_option.isVisible() and p.view.passive()[0] == CLOCK_AREA.region
    assert not p.match_kind.isVisible()
    p.clock_option.click()
    assert p.view.region() == CLOCK_AREA.region and p.view.passive()[0] == AREA
    assert p.match_kind.isVisible() and not p.lines.isVisible()
    p.set_areas(AREA, CLOCK_AREA, split=False)  # desligar volta ao killfeed
    assert p.view.region() == AREA and p.killfeed_option.isChecked()


def test_clock_suggestion_until_marked(qtbot, sample_video):
    p = loaded(qtbot, sample_video, split=True)
    assert p.view.passive()[0] == MATCH_SUGGESTION
    p.clock_option.click()
    assert p.view.region() == MATCH_SUGGESTION and p.view.dashed()


def test_drag_on_clock_emits_match_area(qtbot, sample_video):
    p = loaded(qtbot, sample_video, split=True)
    p.clock_option.click()
    p.match_kind.setCurrentIndex(p.match_kind.findData(CODE))
    with qtbot.waitSignal(p.match_changed) as got:
        drag(qtbot, p.view, (20, 20), (300, 200))
    assert got.args[0].kind == CODE and got.args[0].region == p.view.region()


def test_changing_kind_emits_when_marked(qtbot, sample_video):
    p = loaded(qtbot, sample_video, match=CLOCK_AREA, split=True)
    assert p.match_kind.currentData() == CLOCK
    p.clock_option.click()
    with qtbot.waitSignal(p.match_changed) as got:
        p.match_kind.setCurrentIndex(p.match_kind.findData(CODE))
    assert got.args[0] == MatchArea(CODE, CLOCK_AREA.region)
    assert "recomendado" in p.match_kind.itemText(p.match_kind.findData(CLOCK)).casefold()


def test_test_reads_killfeed_lines(qtbot, sample_video):
    reader = FakeReader()
    p = loaded(qtbot, sample_video, reader)
    p.test_button.click()
    qtbot.waitUntil(lambda: p.lines.count() > 0, timeout=5000)
    lines = [p.lines.item(i).text() for i in range(p.lines.count())]
    assert any("ALECRIM → MUSO" in x and "kill" in x.casefold() for x in lines)
    assert any("MUSO → ALECRIM" in x and "morte" in x.casefold() for x in lines)
    assert reader.shapes == [(180, 320, 3)]
    assert reader.thread is not threading.main_thread()
    assert p.test_button.isEnabled() and p.lines.isVisible()


def test_test_reads_the_clock(qtbot, sample_video):
    p = loaded(qtbot, sample_video, TextReader("I5:l7"), match=CLOCK_AREA, split=True)
    p.clock_option.click()
    p.test_button.click()
    qtbot.waitUntil(lambda: "15:17" in p.status.text(), timeout=5000)


def test_test_reads_the_code(qtbot, sample_video):
    p = loaded(qtbot, sample_video, TextReader("PARTIDA: 1977254"), split=True)
    p.clock_option.click()
    p.match_kind.setCurrentIndex(p.match_kind.findData(CODE))
    p.test_button.click()
    qtbot.waitUntil(lambda: "1977254" in p.status.text(), timeout=5000)


def test_nothing_read_says_so(qtbot, sample_video):
    p = loaded(qtbot, sample_video, TextReader("ALMAS"), split=True)
    p.clock_option.click()
    p.test_button.click()
    qtbot.waitUntil(lambda: "não li um relógio" in p.status.text().casefold(), timeout=5000)


def test_old_test_result_is_dropped(qtbot, sample_video):
    go = threading.Event()

    class Slow:
        def read(self, image):
            go.wait(5)
            raise RuntimeError("antigo")

    p = loaded(qtbot, sample_video, Slow())
    p.test_button.click()
    p.view.changed.emit()
    go.set()
    qtbot.wait(300)
    assert "antigo" not in p.status.text()


def test_moving_time_drops_old_result(qtbot, sample_video):
    go = threading.Event()

    class Slow:
        def read(self, image):
            go.wait(5)
            raise RuntimeError("antigo")

    p = loaded(qtbot, sample_video, Slow())
    p.test_button.click()
    p.time.setValue(5)
    assert not p.test_button.isEnabled()
    go.set()
    qtbot.wait(300)
    assert "antigo" not in p.status.text()


def test_reader_error_is_text(qtbot, sample_video):
    p = loaded(qtbot, sample_video, FakeReader(RuntimeError("leitor quebrado")))
    p.test_button.click()
    qtbot.waitUntil(lambda: "leitor quebrado" in p.status.text(), timeout=5000)
    assert p.test_button.isEnabled()


def test_drag_while_loading_still_shows_new_frame(qtbot, sample_video):
    p = loaded(qtbot, sample_video)
    old = p.view.image().copy()
    p.time.setValue(20)
    p.view.changed.emit()
    assert not p.test_button.isEnabled()
    qtbot.waitUntil(p.test_button.isEnabled, timeout=10000)
    assert not np.array_equal(p.view.image(), old)


def test_abandon_does_not_wait_for_a_slow_reader(qtbot, sample_video):
    go = threading.Event()

    def slow():
        go.wait(5)
        raise RuntimeError("x")

    p = loaded(qtbot, sample_video)
    p._reader_factory = slow
    p.test_button.click()
    start = time.monotonic()
    p.abandon()
    assert time.monotonic() - start < 1
    go.set()
    worker.finish_all()


def test_suggestion_can_be_used(qtbot, sample_video):
    p = loaded(qtbot, sample_video, region=None, split=True)
    assert p.use_button.isVisible()
    with qtbot.waitSignal(p.region_changed) as got:
        p.use_button.click()
    assert got.args[0] == SUGGESTION and not p.view.dashed()
    p.clock_option.click()
    assert p.use_button.isVisible()
    with qtbot.waitSignal(p.match_changed) as got:
        p.use_button.click()
    assert got.args[0] == MatchArea(CLOCK, MATCH_SUGGESTION) and not p.use_button.isVisible()


def test_hint_shown_while_suggestion(qtbot, sample_video):
    p = loaded(qtbot, sample_video, region=None)
    assert p.status.text() == tr("preview.hint")
    drag(qtbot, p.view, (20, 20), (300, 200))
    assert p.status.text() != tr("preview.hint")


def test_raw_text_shown_when_nothing_read(qtbot, sample_video):
    p = loaded(qtbot, sample_video, TextReader("ALMAS"), split=True)
    p.clock_option.click()
    p.test_button.click()
    qtbot.waitUntil(lambda: "não li um relógio" in p.status.text().casefold(), timeout=5000)
    assert "ALMAS" in p.status.text()
    p.killfeed_option.click()
    p.test_button.click()
    qtbot.waitUntil(lambda: "ALMAS" in p.status.text(), timeout=5000)


def test_preview_test_names_player(qtbot, sample_video):
    p = loaded(qtbot, sample_video, FakeReader())
    p.set_reading(["ALECRIM", "MUSO"], 80, [], players=[["ALECRIM"], ["MUSO"]])
    p.test_button.click()
    qtbot.waitUntil(lambda: p.lines.count() > 0, timeout=5000)
    assert [p.lines.item(i).text() for i in range(p.lines.count())] == [
        "ALECRIM → MUSO: kill de ALECRIM", "MUSO → ALECRIM: kill de MUSO"]


def test_preview_test_names_the_dead_player(qtbot, sample_video):
    p = loaded(qtbot, sample_video, FakeReader())
    p.set_reading(["MUSO"], 80, [], players=[["MUSO"]])
    p.test_button.click()
    qtbot.waitUntil(lambda: p.lines.count() > 0, timeout=5000)
    assert [p.lines.item(i).text() for i in range(p.lines.count())] == [
        "ALECRIM → MUSO: morte de MUSO", "MUSO → ALECRIM: kill de MUSO"]
