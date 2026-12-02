import os
import subprocess
import sys

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt

from hadec.gui import style
from hadec.gui.preview import RegionView
from hadec.models import Region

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
