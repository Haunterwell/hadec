import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from hadec import analyze as mod
from hadec import ocr
from hadec.analyze import analyze
from hadec.media import MediaError
from hadec.models import Region, TextBox, VideoInfo

INFO = VideoInfo("vod.mp4", 100.0, 1920, 1080, 60.0, "h264", "aac")
KILL = {100: "MUSO", 200: "PAPAIA"}


def image(value):
    return np.full((20, 40, 3), value, np.uint8)


class FakeReader:
    """Vários ao mesmo tempo; as primeiras leituras são as que mais demoram."""

    def __init__(self, lines, workers=3, delay=lambda n: 0.06 if n % 3 == 1 else 0.01, fail=None):
        self.lines, self.workers, self.delay, self.fail = lines, workers, delay, fail
        self.calls = self.now = self.most = 0
        self.lock = threading.Lock()

    def read(self, img):
        value = int(img[0, 0, 0])
        with self.lock:
            self.calls += 1
            n = self.calls
            self.now += 1
            self.most = max(self.most, self.now)
        time.sleep(self.delay(n))
        with self.lock:
            self.now -= 1
        if self.fail == value:
            raise RuntimeError("ocr")
        target = self.lines.get(value)
        if not target:
            return []
        return [TextBox(text, x, 10, 60, 9, 1.0) for text, x in (("ALECRIM", 10), (target, 150))]


def go(frames, reader, cancelled=lambda: False, refine=False, progress=lambda p: None):
    options = mod.Options(["ALECRIM"], Region(0, 0, 1, 1), 0.0, 100.0, 2.0, 80.0, [], "auto")
    return analyze(INFO, options, reader, progress, cancelled,
                   source=lambda *a: iter(frames), refine=refine)


VIDEO = [(t, image(v)) for t, v in
         [(0, 0), (2, 100), (4, 100), (6, 20), (30, 200), (32, 200), (34, 40), (50, 100), (52, 60)]]


def test_parallel_result_is_the_same_as_one_by_one():
    many, got = FakeReader(KILL), []
    result = go(VIDEO, many, progress=got.append)
    assert result == go(VIDEO, FakeReader(KILL, workers=1))
    assert [k.target for k in result.kills][:2] == ["MUSO", "PAPAIA"]
    assert many.most > 1 and many.calls == 7  # quadro igual ao anterior não é relido
    assert got == sorted(got) and got[-1] == 1.0


def test_one_reader_never_reads_two_at_once():
    reader = FakeReader(KILL, workers=1)
    go(VIDEO, reader)
    assert reader.most == 1


def test_few_frames_wait_in_memory():
    reader, ahead = FakeReader({}, delay=lambda n: 0.02), []

    def frames():
        for n in range(40):
            ahead.append(n - reader.calls)
            yield float(n), image(n * 40 % 240)

    go(frames(), reader)
    assert max(ahead) <= 2 * reader.workers


def test_decoder_error_keeps_what_was_being_read():
    def frames():
        yield 0, image(0)
        yield 2, image(100)
        yield 4, image(100)
        raise MediaError("quebrou")

    r = go(frames(), FakeReader(KILL, delay=lambda n: 0.05))
    assert not r.completed and [k.target for k in r.kills] == ["MUSO"] and len(r.warnings) == 1


def test_cancel_keeps_what_was_being_read():
    seen = []

    def frames():
        for t, v in [(0, 100), (2, 100), (20, 200)]:
            seen.append(t)
            yield t, image(v)

    r = go(frames(), FakeReader(KILL, delay=lambda n: 0.05), cancelled=lambda: len(seen) > 2)
    assert not r.completed and r.warnings == [] and [k.target for k in r.kills] == ["MUSO"]


def test_reading_error_stops_at_that_point():
    r = go(VIDEO, FakeReader(KILL, fail=20))
    assert not r.completed and [k.target for k in r.kills] == ["MUSO"]
    assert [w.code for w in r.warnings] == ["internal"]


def test_kills_are_refined_at_the_same_time(monkeypatch):
    def crops(info, region, start, end, fps, gpu):
        target = 100 if start < 20 else 200
        for t in np.arange(start, end, 0.25):
            yield float(t), image(target if t >= start + 1 else 0)

    monkeypatch.setattr(mod, "iter_crops", crops)
    frames = [(t, image(v)) for t, v in [(10, 0), (12, 100), (14, 100), (40, 0), (42, 200), (44, 200)]]
    r = go(frames, FakeReader(KILL, delay=lambda n: 0.03), refine=True)
    assert [(k.time, k.target) for k in r.kills] == [(11, "MUSO"), (41, "PAPAIA")]


@pytest.mark.parametrize("cores, expected", [(None, 1), (2, 1), (4, 1), (6, 2), (8, 2), (12, 4), (32, 4)])
def test_readers_for_each_processor(cores, expected):
    assert ocr.readers_for(cores) == expected


def test_reader_uses_one_engine_per_thread(monkeypatch):
    made, busy, most, lock = [], [], [], threading.Lock()

    class Engine:
        def __init__(self, params):
            made.append(params)

        def __call__(self, img, **k):
            with lock:
                assert self not in busy
                busy.append(self)
                most.append(len(busy))
            time.sleep(0.03)
            with lock:
                busy.remove(self)
            return SimpleNamespace(boxes=None, txts=None)

    monkeypatch.setattr(ocr, "RapidOCR", Engine)
    reader = ocr.Reader(workers=3)
    assert len(made) == 1  # os outros só quando forem precisos
    threads = [threading.Thread(target=reader.read, args=(image(0),)) for _ in range(9)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(made) == 3 and max(most) == 3 and len(most) == 9
    assert made[0]["EngineConfig.onnxruntime.intra_op_num_threads"] == 2


def test_single_reader_uses_the_whole_processor(monkeypatch):
    made = []
    monkeypatch.setattr(ocr, "RapidOCR", lambda params: made.append(params) or object())
    ocr.Reader(workers=1)
    assert "EngineConfig.onnxruntime.intra_op_num_threads" not in made[0]


def test_extra_engine_that_fails_to_load_falls_back_to_the_first(monkeypatch):
    class Engine:
        count = 0

        def __init__(self, params):
            Engine.count += 1
            if Engine.count > 1:
                raise MemoryError("sem memória")

        def __call__(self, img, **k):
            time.sleep(0.03)
            return SimpleNamespace(boxes=None, txts=None)

    monkeypatch.setattr(ocr, "RapidOCR", Engine)
    reader, errors = ocr.Reader(workers=3), []

    def read():
        try:
            reader.read(image(0))
        except BaseException as e:
            errors.append(e)

    threads = [threading.Thread(target=read) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5)
    assert errors == [] and not any(t.is_alive() for t in threads)
