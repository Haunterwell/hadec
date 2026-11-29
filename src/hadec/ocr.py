"""Leitura do killfeed com RapidOCR, sem internet."""

import os
import queue
import threading

import cv2
import numpy as np
from rapidocr import RapidOCR

from . import gpu
from .models import Notice, TextBox


# medido: quatro leitores de 2 threads leem 1,6x mais que um usando tudo; mais que isso não ajuda
_MOST, _THREADS = 4, 2


def readers_for(cores: int | None) -> int:
    return max(1, min(_MOST, (cores or 1) // 3))


class Reader:
    """Pode ser usado por várias linhas; cada leitura simultânea tem o seu motor."""

    def __init__(self, scale: float = 3.0, workers: int | None = None, device: str = "cpu"):
        self.scale = scale
        self.workers = workers or readers_for(os.cpu_count())
        self._free: queue.SimpleQueue = queue.SimpleQueue()
        self._lock = threading.Lock()
        self._missing = self.workers - 1
        self._device, self._gpu = device, None
        first = self._new()
        if device == "gpu":
            try:
                cpu = first._load_det_model().session.session
                self._gpu = gpu.pick(cpu._model_path, cpu, self.workers)
                self._use_gpu(first)
            except Exception:  # sem placa utilizável: tudo na CPU
                self._gpu = None
        self._free.put(first)

    @property
    def warning(self) -> Notice | None:
        if self._device != "gpu":
            return None
        if self._gpu is None:
            return Notice("ocr_no_gpu", "Nenhuma placa de vídeo foi mais rápida que a CPU; "
                                        "o texto foi lido na CPU")
        if self._gpu.broken:
            return Notice("ocr_gpu_broken", "A placa de vídeo falhou durante a leitura; "
                                            "o resto do texto foi lido na CPU")
        return None

    def _use_gpu(self, engine: RapidOCR) -> None:
        if self._gpu:
            holder = engine._load_det_model().session
            holder.session = gpu.Detector(self._gpu, holder.session)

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
                    self._use_gpu(engine)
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
