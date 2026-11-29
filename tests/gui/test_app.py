import os
import subprocess
import sys

CODE = """
from PySide6.QtCore import QTimer
from hadec.gui import app, main_window
show = main_window.MainWindow.show
def opened(w):
    show(w)
    QTimer.singleShot(100, w.close)
main_window.MainWindow.show = opened
raise SystemExit(app.main())
"""


def test_program_closes_without_crashing(tmp_path):
    env = os.environ | {"APPDATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}
    runs = [subprocess.Popen([sys.executable, "-c", CODE], env=env | {"APPDATA": str(tmp_path / str(i))},
                             stderr=subprocess.DEVNULL) for i in range(8)]
    assert [r.wait(60) for r in runs] == [0] * 8
