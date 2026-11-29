"""Localização do texto na placa de vídeo (DirectML); o reconhecimento continua na CPU."""

import threading
import time

import cv2
import numpy as np

_DEVICES = 4
_SIDE = 960
_DIFFERENCE = 0.05
_PREPARE = 15.0  # segundos


class Gpu:
    """Uma placa para todos os leitores: dois pedidos ao mesmo tempo derrubam o programa."""

    def __init__(self, session):
        self._session, self._lock = session, threading.Lock()
        self.broken = False

    def run(self, names, feed):
        with self._lock:
            if not self.broken:
                try:
                    return self._session.run(names, feed)
                except Exception:  # placa removida, sem memória, driver reiniciado
                    self.broken = True
        return None


class Detector:
    """Fica no lugar da sessão do leitor; se a placa falhar, usa a sessão da CPU."""

    def __init__(self, gpu: Gpu, cpu):
        self._gpu, self._cpu = gpu, cpu

    def run(self, names, feed):
        out = self._gpu.run(names, feed)
        return self._cpu.run(names, feed) if out is None else out

    def get_inputs(self):
        return self._cpu.get_inputs()

    def get_outputs(self):
        return self._cpu.get_outputs()


def open_device(path: str, device: int):
    from onnxruntime import InferenceSession, SessionOptions

    options = SessionOptions()
    options.log_severity_level = 4
    options.enable_mem_pattern = False  # exigência do DirectML
    return InferenceSession(path, sess_options=options, enable_fallback=0,
                            providers=[("DmlExecutionProvider", {"device_id": str(device)}),
                                       "CPUExecutionProvider"])


def _sample() -> np.ndarray:
    """Uma imagem com texto, para conferir se a placa responde como a CPU."""
    image = np.zeros((_SIDE, _SIDE, 3), np.uint8)
    for n in range(6):
        cv2.putText(image, f"HADEC {n} KILL", (40, 120 + 140 * n), cv2.FONT_HERSHEY_SIMPLEX, 2,
                    (255, 255, 255), 4)
    return (image.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]


def _timed(session, names, feed) -> tuple[float, np.ndarray]:
    start = time.perf_counter()
    out = session.run(names, feed)[0]
    return time.perf_counter() - start, out


def pick(path: str, cpu, workers: int) -> Gpu | None:
    """A placa mais rápida que dê a mesma resposta da CPU; None se nenhuma compensar."""
    names = [o.name for o in cpu.get_outputs()]
    feed = {cpu.get_inputs()[0].name: _sample()}
    _timed(cpu, names, feed)
    alone, expected = _timed(cpu, names, feed)
    limit, best = alone / workers, None  # na CPU os leitores trabalham juntos
    for device in range(_DEVICES):
        try:
            session = open_device(path, device)
            first, out = _timed(session, names, feed)
            if first > _PREPARE:  # na primeira vez o driver ainda prepara a placa
                continue
            if not np.allclose(out, expected, rtol=0, atol=_DIFFERENCE):
                continue
            taken = min(_timed(session, names, feed)[0] for _ in range(2))
        except Exception:
            continue
        if taken < limit:
            limit, best = taken, session
    return Gpu(best) if best else None
