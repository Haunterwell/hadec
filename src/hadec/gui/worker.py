"""Tarefas em segundo plano."""

import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot
from shiboken6 import isValid

from ..media import MediaError
from ..models import Notice


class Worker(QThread):
    """Executa `function(progress, cancelled)` fora da linha da interface."""

    progress = Signal(float)
    done = Signal(object)
    failed = Signal(object)

    def __init__(self, function: Callable, parent=None):
        super().__init__(parent)
        self._function = function
        self._stop = threading.Event()

    def cancel(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            result = self._function(self.progress.emit, self._stop.is_set)
        except MediaError as e:
            self.failed.emit(e.notice())
        except Exception as e:
            detail = str(e) or type(e).__name__
            self.failed.emit(Notice("internal", f"Erro inesperado: {detail}", {"detail": detail}))
        else:
            self.done.emit(result)


_left: set["Jobs"] = set()


def finish_all() -> None:
    """Espera as tarefas abandonadas, antes de o programa terminar."""
    for jobs in list(_left):
        jobs.stop()


class Jobs(QObject):
    """Guarda as tarefas em andamento de uma janela, para esperar por elas ao fechar."""

    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running: dict[Worker, tuple] = {}
        self._active = True

    def start(self, function: Callable, done: Callable, failed: Callable,
              progress: Callable | None = None) -> Worker:
        worker = Worker(function)  # sem dono no Qt: quem guarda é self._running
        self._running[worker] = (done, failed, progress)
        # ligar a métodos deste QObject garante que rodem na linha da interface
        worker.done.connect(self._done)
        worker.failed.connect(self._failed)
        worker.progress.connect(self._progress)
        worker.finished.connect(self._finished)
        worker.start()
        return worker

    def busy(self) -> bool:
        return bool(self._running)

    def stop(self) -> None:
        """Cancela tudo, espera e descarta os resultados pendentes."""
        self._active = False
        for worker in list(self._running):
            worker.cancel()
        for worker in list(self._running):
            worker.wait()
        self._running.clear()
        _left.discard(self)

    def abandon(self) -> None:
        """Cancela e descarta os resultados sem esperar (o OCR pode demorar a carregar)."""
        self._active = False
        for worker in self._running:
            worker.cancel()
        if self._running:
            self.setParent(None)
            _left.add(self)

    def _call(self, index: int, value) -> None:
        callbacks = self._running.get(self.sender())
        if self._active and callbacks and callbacks[index]:
            callbacks[index](value)

    @Slot(object)
    def _done(self, value) -> None:
        self._call(0, value)

    @Slot(object)
    def _failed(self, value) -> None:
        self._call(1, value)

    @Slot(float)
    def _progress(self, value: float) -> None:
        self._call(2, value)

    @Slot()
    def _finished(self) -> None:
        worker = self.sender()
        if worker in self._running:
            worker.wait()
            del self._running[worker]
        if not self._running:
            _left.discard(self)
            # a janela dona pode ter sido destruída enquanto a tarefa terminava
            if self._active and isValid(self):
                self.idle.emit()
