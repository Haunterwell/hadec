"""Inicialização da interface."""

import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .. import settings as store
from ..i18n import tr
from . import style
from .dialogs import TITLE
from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("HADEC")
    app.setApplicationDisplayName(TITLE)
    style.apply(app)
    path = store.settings_path()
    settings, restored = store.load(path)
    window = MainWindow(settings, path)
    window.show()
    if restored:
        QTimer.singleShot(0, lambda: window.show_info(tr("main.settings_restored")))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
