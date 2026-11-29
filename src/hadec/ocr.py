"""Leitura do killfeed com RapidOCR, sem internet."""

import os
import queue
import threading

import cv2
import numpy as np
from rapidocr import RapidOCR

from .models import TextBox


# medido: quatro leitores de 2 threads leem 1,6x mais que um usando tudo; mais que isso não ajuda
_MOST, _THREADS = 4, 2


def readers_for(cores: int | None) -> int:
    return max(1, min(_MOST, (cores or 1) // 3))


class Reader:
    """Pode ser usado por várias linhas; cada leitura simultânea tem o seu motor."""

    def __init__(self, scale: float = 3.0, workers: int | None = None):
        self.scale = scale
        self.workers = workers or readers_for(os.cpu_count())
        self._free: queue.SimpleQueue = queue.SimpleQueue()
        self._lock = threading.Lock()
        self._missing = self.workers - 1
        self._free.put(self._new())

    def _new(self) -> RapidOCR:
        params = {"Global.log_level": "critical", "Global.use_cls": False}
        if self.workers > 1:
            params["EngineConfig.onnxruntime.intra_op_num_threads"] = _THREADS
        return RapidOCR(params=params)

    def _take(self) -> RapidOCR:
        try:
            return self._free.get_nowait()
        except queue.Empty:
            pass
        with self._lock:
            if self._missing:
                try:
                    engine = self._new()
                    self._missing -= 1
                    return engine
                except Exception:  # sem memória: segue com os que já existem
                    self._missing = 0
        return self._free.get()

    def read(self, image: np.ndarray) -> list[TextBox]:
        big = cv2.resize(image, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_CUBIC)
        engine = self._take()
        try:
            out = engine(big, use_det=True, use_cls=False, use_rec=True)
        finally:
            self._free.put(engine)
        if out.boxes is None or out.txts is None:
            return []
        boxes = []
        for points, text, score in zip(out.boxes, out.txts, out.scores):
            left, top = np.min(points, axis=0) / self.scale
            right, bottom = np.max(points, axis=0) / self.scale
            boxes.append(TextBox(text, float(left), float(top), float(right - left),
                                 float(bottom - top), float(score)))
        return boxes
