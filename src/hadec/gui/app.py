"""Inicialização da interface."""

import ctypes
import sys
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QLockFile, QTimer
from PySide6.QtWidgets import QApplication

from .. import settings as store
from ..i18n import tr
from ..settings import Settings
from . import dialogs, style
from .language import apply_language, release_language
from .main_window import MainWindow


def error_hook(log: Path) -> Callable:
    """Sem console, um erro inesperado sumiria: grava no arquivo e avisa uma vez."""
    warned = False

    def hook(kind, error, trace) -> None:
        nonlocal warned
        text = "".join(traceback.format_exception(kind, error, trace))
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as f:
                f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}")
        except OSError:
            pass
        if sys.stderr:
            sys.stderr.write(text)
        if not warned:
            warned = True
            dialogs.show_error(None, tr("main.unexpected", detail=str(error), file=str(log)))

    return hook


def single_instance(path: Path) -> QLockFile | None:
    """Duas janelas abertas gravariam a configuração uma por cima da outra."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(path))
    lock.setStaleLockTime(0)  # vale enquanto o outro processo existir
    if lock.tryLock(100):
        return lock
    return None if lock.error() == QLockFile.LockError.LockFailedError else lock


def start_settings(path: Path) -> tuple[Settings, Path | None, str | None]:
    """Configurações, onde gravar (None = não gravar) e o aviso a mostrar."""
    try:
        settings, restored = store.load(path)
    except OSError:
        return Settings.defaults(), None, "main.settings_unreadable"
    return settings, path, "main.settings_restored" if restored else None


def own_taskbar_icon() -> None:
    """Sem isto o Windows agrupa a janela com o Python e mostra o ícone dele."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HADEC.DeadlockVodCut")
    except (AttributeError, OSError):
        pass


def main() -> int:
    own_taskbar_icon()
    app = QApplication(sys.argv)
    app.setApplicationName("HADEC")
    style.apply(app)
    sys.excepthook = error_hook(store.data_folder() / "erros.log")
    settings, path, message = start_settings(store.settings_path())
    apply_language(settings.language)
    try:
        lock = single_instance(store.data_folder() / "hadec.lock")
    except OSError:
        lock = QLockFile("")
    if lock is None:
        dialogs.show_info(None, tr("main.already_open"))
        release_language()
        return 0
    window = MainWindow(settings, path)
    window.show()
    if message:
        QTimer.singleShot(0, lambda: window.show_info(tr(message)))
    code = app.exec()
    # a janela e o tradutor têm de sumir antes do QApplication
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    del window
    release_language()
    return code


if __name__ == "__main__":
    sys.exit(main())
