import json
from pathlib import Path

import numpy as np
import pytest

from hadec import analyze as mod
from hadec.analyze import Options, Result, analyze
from hadec.media import MediaError
from hadec.models import Region, TextBox, VideoInfo
from hadec.project import load_project, save_project

INFO = VideoInfo(Path("vod.mp4"), 100.0, 1920, 1080, 60.0, "h264", "aac")


def options(**k):
    base = dict(names=["ALECRIM"], region=Region(0, 0, 1, 1), start=0.0, end=100.0, fps=2.0,
                tolerance=80.0, ignored=["BOLSA DE ALMAS"])
    return Options(**(base | k))


def image(value):
    return np.full((20, 40, 3), value, np.uint8)


class FakeReader:
    """Lê o que a cor da imagem indica."""

    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def read(self, img):
        self.calls += 1
        return [TextBox(t, x, 10 + 30 * n, 60, 9, 1.0)
                for n, pair in enumerate(self.lines.get(int(img[0, 0, 0]), []))
                for t, x in zip(pair, (10, 150))]


KILL = {100: [("ALECRIM", "MUSO")], 200: [("ALECRIM", "PAPAIA")]}


def run(frames, reader=None, opts=None, cancelled=lambda: False, refine=False):
    reader = reader or FakeReader(KILL)
    return analyze(INFO, opts or options(), reader, lambda p: None, cancelled,
                   source=lambda info, o: iter(frames), refine=refine)


def test_finds_kill_and_ignores_death():
    reader = FakeReader({100: [("ALECRIM", "MUSO")], 50: [("MUSO", "ALECRIM")]})
    r = run([(0, image(0)), (2, image(100)), (4, image(100)), (30, image(50))], reader)
    assert [(k.time, k.target, k.confirmed) for k in r.kills] == [(2, "MUSO", True)]
    assert r.completed and r.warnings == []


def test_reuses_unchanged():
    reader = FakeReader(KILL)
    r = run([(0, image(100)), (2, image(100)), (4, image(100))], reader)
    assert reader.calls == 1 and r.kills[0].frames == 3


def test_cancel_keeps_kills():
    seen = []

    def frames():
        for t, v in [(0, 100), (2, 100), (20, 200)]:
            seen.append(t)
            yield t, image(v)

    r = run(frames(), cancelled=lambda: len(seen) > 2)
    assert r.completed is False and [k.target for k in r.kills] == ["MUSO"]


def test_decoder_error_keeps_kills():
    def frames():
        yield 0, image(100)
        yield 2, image(100)
        raise MediaError("quebrou")

    r = run(frames())
    assert r.completed is False and len(r.kills) == 1 and len(r.warnings) == 1


def test_progress_reaches_one():
    got = []
    analyze(INFO, options(), FakeReader({}), got.append, lambda: False,
            source=lambda *a: iter([(50.0, image(0))]), refine=False)
    assert got == sorted(got) and got[-1] == 1.0 and 0.5 in got


def test_common_names_when_empty():
    reader = FakeReader({100: [("TOMILHO", "MUSO")]})
    r = run([(0, image(100)), (2, image(100))], reader)
    assert r.kills == [] and r.common_names == ["TOMILHO"]


def test_short_gap_uses_keyframes(monkeypatch):
    monkeypatch.setattr(mod, "keyframe_gap", lambda *a: 2.0)
    monkeypatch.setattr(mod, "iter_keyframes", lambda *a: iter([(99.8, "chave")]))
    monkeypatch.setattr(mod, "iter_crops", lambda *a: iter([(99.5, "fps")]))
    assert list(mod.default_source(INFO, options())) == [(99.8, "chave")]
    monkeypatch.setattr(mod, "keyframe_gap", lambda *a: 5.0)
    assert list(mod.default_source(INFO, options())) == [(99.5, "fps")]


def test_refine_moves_to_first_appearance(monkeypatch):
    asked = []

    def crops(info, region, start, end, fps):
        asked.append((start, end))
        for t in np.arange(start, end, 0.25):
            yield float(t), image(100 if t >= 11.25 else 0)

    monkeypatch.setattr(mod, "iter_crops", crops)
    r = run([(8, image(0)), (10, image(0)), (12, image(100)), (14, image(100))], refine=True)
    assert asked == [(10, 12)] and r.kills[0].time == 11.25


def test_refine_failure_keeps_original_time(monkeypatch):
    def crops(*a):
        raise MediaError("x")

    monkeypatch.setattr(mod, "iter_crops", crops)
    r = run([(10, image(0)), (12, image(100)), (14, image(100))], refine=True)
    assert r.kills[0].time == 12


def test_project_roundtrip(tmp_path):
    r = run([(0, image(100)), (2, image(100))])
    p = tmp_path / "análise.json"
    save_project(p, INFO, options(), r)
    assert load_project(p) == (INFO, options(), r)
    assert '"version": 2' in p.read_text(encoding="utf-8")


def test_project_invalid(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{}", encoding="utf-8")
    with pytest.raises(MediaError):
        load_project(p)


def test_result_type():
    assert isinstance(run([]), Result)


def test_project_saved_with_the_old_decoding_choice(tmp_path):
    r, p = run([(0, image(100)), (2, image(100))]), tmp_path / "a.json"
    save_project(p, INFO, options(), r)
    data = json.loads(p.read_text(encoding="utf-8"))
    data["options"]["decode"] = "gpu"
    p.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(p) == (INFO, options(), r)


TEAM = {100: [("ALECRIM", "NUVEM")], 150: [("ALECR1M", "NUVEM"), ("MUSO", "PEDRA")],
        200: [("PAPAIA", "X")]}


def test_analyze_championship():
    opts = options(names=["ALECRIM", "MUSO"], players=[["ALECRIM", "ALECR1M"], ["MUSO"]])
    r = run([(5, image(100)), (5.5, image(100)), (9, image(150)), (9.5, image(150)),
             (30, image(200))], FakeReader(TEAM), opts)
    assert [(k.player, k.target) for k in r.kills] == [("ALECRIM", "NUVEM"), ("MUSO", "PEDRA")]


def test_normal_mode_sets_player():
    r = run([(0, image(100)), (2, image(100))])
    assert [k.player for k in r.kills] == ["ALECRIM"]


def test_groups():
    assert options().groups() == [["ALECRIM"]]
    assert options(players=[["A", "B"], ["C"]]).groups() == [["A", "B"], ["C"]]


def test_championship_project_roundtrip(tmp_path):
    opts = options(names=["ALECRIM", "MUSO"], players=[["ALECRIM", "ALECR1M"], ["MUSO"]])
    r = run([(5, image(100)), (5.5, image(100)), (9, image(150)), (9.5, image(150))],
            FakeReader(TEAM), opts)
    p = tmp_path / "c.json"
    save_project(p, INFO, opts, r)
    assert load_project(p) == (INFO, opts, r)


def test_old_project_loads(tmp_path):
    r, p = run([(0, image(100)), (2, image(100))]), tmp_path / "a.json"
    save_project(p, INFO, options(), r)
    data = json.loads(p.read_text(encoding="utf-8"))
    del data["options"]["players"]
    for k in data["result"]["kills"]:
        del k["player"]
    p.write_text(json.dumps(data), encoding="utf-8")
    _, opts, result = load_project(p)
    assert opts.players == [] and [k.player for k in result.kills] == [""]
