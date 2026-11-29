import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from hadec import gpu
from hadec.analyze import Options, analyze
from hadec.models import Notice, Region, VideoInfo

IMAGE = np.zeros((1, 3, 8, 8), np.float32)


class Session:
    def __init__(self, delay=0.0, value=0.0, error=None):
        self.delay, self.value, self.error = delay, value, error
        self.now = self.most = self.calls = 0

    def run(self, names, feed):
        self.calls += 1
        self.now += 1
        self.most = max(self.most, self.now)
        time.sleep(self.delay)
        self.now -= 1
        if self.error:
            raise self.error
        return [np.full((1, 1, 8, 8), self.value, np.float32)]

    def get_inputs(self):
        return [SimpleNamespace(name="x")]

    def get_outputs(self):
        return [SimpleNamespace(name="y")]


def devices(monkeypatch, *sessions):
    opened = []

    def opener(path, device):
        opened.append(device)
        if device >= len(sessions):
            raise RuntimeError("não existe")
        if isinstance(sessions[device], Exception):
            raise sessions[device]
        return sessions[device]

    monkeypatch.setattr(gpu, "open_device", opener)
    return opened


def test_picks_the_fastest_device(monkeypatch):
    slow, fast = Session(0.03), Session(0.005)
    devices(monkeypatch, slow, fast)
    assert gpu.pick("m", Session(0.2), 4)._session is fast


def test_device_slower_than_the_processor_is_not_used(monkeypatch):
    devices(monkeypatch, Session(0.06))
    assert gpu.pick("m", Session(0.1), 4) is None  # quatro leitores na CPU rendem mais


def test_device_with_different_answer_is_not_used(monkeypatch):
    devices(monkeypatch, Session(0.001, value=0.5), Session(0.01))
    assert gpu.pick("m", Session(0.2), 2)._session.delay == 0.01


def test_invalid_numbers_are_not_accepted(monkeypatch):
    devices(monkeypatch, Session(0.001, value=float("nan")))
    assert gpu.pick("m", Session(0.2), 2) is None


def test_device_that_fails_does_not_hide_the_next(monkeypatch):
    good = Session(0.005)
    devices(monkeypatch, RuntimeError("driver"), Session(error=RuntimeError("x")), good)
    assert gpu.pick("m", Session(0.2), 2)._session is good


def test_no_device(monkeypatch):
    devices(monkeypatch)
    assert gpu.pick("m", Session(0.1), 2) is None


class Cold(Session):
    """Na primeira vez o driver prepara a placa para este programa."""

    def run(self, names, feed):
        self.delay = 0.005 if self.calls else 0.8
        return super().run(names, feed)


def test_slow_first_run_does_not_discard_the_device(monkeypatch):
    cold = Cold()
    devices(monkeypatch, cold)
    assert gpu.pick("m", Session(0.04), 2)._session is cold


def test_hopeless_device_is_dropped_after_one_run(monkeypatch):
    monkeypatch.setattr(gpu, "_PREPARE", 0.1)
    slow = Session(0.2)
    devices(monkeypatch, slow)
    assert gpu.pick("m", Session(0.01), 2) is None and slow.calls == 1


def test_one_request_at_a_time():
    session = Session(0.01)
    shared = gpu.Gpu(session)
    detectors = [gpu.Detector(shared, Session()) for _ in range(4)]
    threads = [threading.Thread(target=d.run, args=(["y"], {"x": IMAGE})) for d in detectors]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert session.most == 1 and session.calls == 4


def test_failure_continues_on_the_processor():
    session, cpu = Session(error=RuntimeError("placa removida")), Session(value=7)
    shared = gpu.Gpu(session)
    detector = gpu.Detector(shared, cpu)
    for _ in range(2):
        assert detector.run(["y"], {"x": IMAGE})[0][0, 0, 0, 0] == 7
    assert shared.broken and session.calls == 1  # não insiste
    assert detector.get_inputs()[0].name == "x"


class Reader:
    workers = 1

    def __init__(self, warning=None):
        self.warning = warning

    def read(self, image):
        return []


def test_analysis_tells_when_the_gpu_was_not_used():
    info = VideoInfo("v.mp4", 10.0, 1920, 1080, 60.0, "h264", "aac")
    options = Options(["A"], Region(0, 0, 1, 1), 0.0, 10.0, 2.0, 80.0, [])
    note = Notice("ocr_no_gpu", "x")
    for reader, expected in ((Reader(note), [note]), (Reader(), [])):
        r = analyze(info, options, reader, lambda p: None, lambda: False, source=lambda *a: iter([]))
        assert r.completed and r.warnings == expected


def test_reader_on_the_gpu(monkeypatch):
    from hadec import ocr
    made = []

    class Engine:
        def __init__(self, params):
            self.cpu = Session()
            self.text_det = SimpleNamespace(session=SimpleNamespace(session=self.cpu))
            self.cpu._model_path = "det.onnx"
            made.append(self)

        def _load_det_model(self):
            return self.text_det

        def __call__(self, img, **k):
            time.sleep(0.02)
            return SimpleNamespace(boxes=None, txts=None)

    monkeypatch.setattr(ocr, "RapidOCR", Engine)
    shared, asked = gpu.Gpu(Session()), []
    monkeypatch.setattr(gpu, "pick", lambda *a: asked.append(a) or shared)
    reader = ocr.Reader(workers=2, device="gpu")
    threads = [threading.Thread(target=reader.read, args=(np.zeros((9, 9, 3), np.uint8),))
               for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(made) == 2 and asked == [("det.onnx", made[0].cpu, 2)]
    assert all(e.text_det.session.session._gpu is shared for e in made)
    assert reader.warning is None
    shared.broken = True
    assert reader.warning.code == "ocr_gpu_broken"
    monkeypatch.setattr(gpu, "pick", lambda *a: None)
    assert ocr.Reader(workers=2, device="gpu").warning.code == "ocr_no_gpu"
    assert ocr.Reader(workers=2).warning is None


def test_unsupported_engine_falls_back_to_the_processor(monkeypatch):
    from hadec import ocr
    monkeypatch.setattr(ocr, "RapidOCR", lambda params: object())
    assert ocr.Reader(workers=1, device="gpu").warning.code == "ocr_no_gpu"


@pytest.mark.parametrize("code", ["ocr_no_gpu", "ocr_gpu_broken"])
def test_warnings_have_text_in_both_languages(code):
    from hadec.i18n import tr
    assert tr(f"error.{code}", "pt") != tr(f"error.{code}", "en")
