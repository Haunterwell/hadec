"""Mudanças do motor pedidas pela interface."""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from hadec import export as emod
from hadec.analyze import Options, Result, analyze
from hadec.cli import main
from hadec.cuts import Cut, clip_name, valid_pattern
from hadec.export import export
from hadec.feed import DEFAULT_IGNORED, group_lines
from hadec.frames import grab_frame, iter_crops
from hadec.media import MediaError, probe
from hadec.models import Kill, Notice, Region, TextBox, VideoInfo
from hadec.project import load_project, save_project

FULL = Region(0, 0, 1, 1)
K = Kill(6.0, "ALECRIM", "MUSO", True, 5, 100)
INFO = VideoInfo(Path("C:/vod.mp4"), 100.0, 1920, 1080, 60.0, "h264", "aac")
OPTIONS = Options(["ALECRIM"], FULL, 0.0, 100.0, 2.0, 80.0, DEFAULT_IGNORED, "auto")


def image(v):
    return np.full((20, 40, 3), v, np.uint8)


def box(text, x, y=44):
    return TextBox(text, x, y, 7 * len(text), 9, 1.0)


class Reader:
    def __init__(self, *boxes, fail_on=None):
        self.boxes, self.fail_on, self.calls = list(boxes), fail_on, 0

    def read(self, img):
        self.calls += 1
        if self.calls == self.fail_on:
            raise RuntimeError("OCR caiu")
        return self.boxes


def run(reader, *frames):
    return analyze(INFO, OPTIONS, reader, lambda p: None, lambda: False,
                   source=lambda *a: iter(frames), refine=False)


def test_unexpected_error_keeps_kills():
    r = run(Reader(box("ALECRIM", 48), box("MUSO", 160), fail_on=3),
            (0, image(0)), (2, image(100)), (4, image(200)))
    assert [k.target for k in r.kills] == ["MUSO"] and r.completed is False
    assert [w.code for w in r.warnings] == ["internal"]


def test_unreadable_target_is_doubtful():
    r = run(Reader(box("ALECRIM", 48), box("777", 160)), (0, image(0)), (2, image(100)))
    assert len(r.kills) == 1 and r.kills[0].confirmed is False


def test_number_before_objective_is_not_a_kill():
    r = run(Reader(box("ALECRIM", 48), box("601", 120), box("BOLSA DE ALMAS", 150)),
            (0, image(0)), (2, image(100)))
    assert r.kills == []


def test_icon_only_line_is_not_a_kill():
    assert group_lines([box("ALECRIM", 48), box("1.021", 100, 66)]) == []


def test_errors_carry_codes(tmp_path):
    p = tmp_path / "x.mp4"
    p.write_bytes(b"nada")
    with pytest.raises(MediaError) as e:
        probe(p)
    assert e.value.code == "unreadable" and e.value.params["name"] == "x.mp4" and str(e.value)


def test_joined_skips_bad_part(sample_video, tmp_path, monkeypatch):
    real, calls = emod._copy, []

    def flaky(*a):
        calls.append(a)
        if len(calls) == 1:
            raise MediaError("falhou")
        return real(*a)

    monkeypatch.setattr(emod, "_copy", flaky)
    r = export(probe(sample_video()), [Cut(2, 5, (K,)), Cut(14, 18, (K,))], "F", tmp_path,
               False, True, lambda p: None, lambda: False)
    assert len(r.files) == 1 and len(r.failures) == 1
    assert abs(probe(r.files[0]).duration - 4) < 0.3


def test_project_path_is_absolute(sample_video, tmp_path, monkeypatch):
    v = sample_video()
    monkeypatch.chdir(v.parent)
    save_project(tmp_path / "p.json", probe(Path(v.name)), OPTIONS, Result([], True, [], []))
    monkeypatch.chdir(os.path.abspath(os.sep))
    assert load_project(tmp_path / "p.json")[0].path.is_file()


def test_project_v1_opens(tmp_path):
    p = tmp_path / "p.json"
    save_project(p, INFO, OPTIONS, Result([K], False, [Notice("damaged", "x", {"name": "a"})], []))
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["version"] == 2
    assert load_project(p)[2].warnings == [Notice("damaged", "x", {"name": "a"})]
    data["version"], data["result"]["warnings"] = 1, ["aviso antigo"]
    p.write_text(json.dumps(data), encoding="utf-8")
    r = load_project(p)[2]
    assert r.kills == [K] and [str(w) for w in r.warnings] == ["aviso antigo"]


def test_cleanup_lock_keeps_report(sample_video, tmp_path, monkeypatch):
    held = []
    real = emod._copy

    def hold(*a):
        real(*a)
        f = open(a[3].parent / "preso.txt", "w")
        held.append(f)

    monkeypatch.setattr(emod, "_copy", hold)
    r = export(probe(sample_video()), [Cut(2, 5, (K,))], "F", tmp_path, True, False,
               lambda p: None, lambda: False)
    for f in held:
        f.close()
    assert len(r.files) == 1 and r.failures == []


@pytest.mark.parametrize("fps", ["0", "-1"])
def test_bad_fps(fps):
    with pytest.raises(SystemExit) as e:
        main(["analyze", "x.mp4", "--name", "F", "--region", "0,0,1,1", "--project", "p.json",
              f"--fps={fps}"])
    assert e.value.code == 2


def test_grab_frame(sample_video):
    info = probe(sample_video())
    got = grab_frame(info, 12)
    assert got.shape == (720, 1280, 3)
    assert np.abs(got.astype(int) - next(iter_crops(info, FULL, 12, 13))[1]).mean() < 1
    with pytest.raises(MediaError):
        grab_frame(info, 500)


def test_pattern():
    cut = Cut(0, 5, (K,))
    assert clip_name("F", 1, cut, "{n} - {vitima}") == "01 - MUSO.mp4"
    assert clip_name("F", 1, cut, "a/b:{n}") == "a_b_01.mp4"
    assert clip_name("F", 3, Cut(0, 5, (Kill(6, "F", "", True, 1, 100),))).endswith("_manual.mp4")
    assert valid_pattern("{jogador}_{n}_{tempo}_{vitima}") and valid_pattern("{n}")
    for bad in ("{x}{n}", "{jogador}", "{n", "{n!r}", "{n:>9}", "{n.x}", "{}{n}", ""):
        assert not valid_pattern(bad), bad
