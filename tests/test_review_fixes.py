"""Regressões achadas na revisão final do motor."""

import signal
import subprocess
from pathlib import Path

import numpy as np
import pytest

from hadec import analyze as amod
from hadec import cli
from hadec.analyze import Options, Result, analyze, default_source
from hadec.cli import main
from hadec.export import export
from hadec.cuts import Cut
from hadec.feed import group_lines
from hadec.media import MediaError, find_tool, probe
from hadec.models import Kill, Region, TextBox
from hadec.project import load_project, save_project
from hadec.tracker import Tracker

FULL = Region(0, 0, 1, 1)
K = Kill(6.0, "ALECRIM", "MUSO", True, 5, 100)


def options(end=30.0, **k):
    base = dict(names=["ALECRIM"], region=FULL, start=0.0, end=end, fps=2.0, tolerance=80.0,
                ignored=[], decode="auto")
    return Options(**(base | k))


class NoText:
    def read(self, image):
        return []


def make(path: Path, *args: str) -> Path:
    subprocess.run([str(find_tool("ffmpeg")), "-v", "error", "-y", *args, "-c:v", "libopenh264",
                    "-b:v", "2M", "-g", "60", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


# I1
def test_dropped_frames_do_not_reject_clips(tmp_path):
    v = make(tmp_path / "v.mp4", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=60",
             "-vf", "select='not(between(t,20,32))'", "-fps_mode", "vfr")
    info = probe(v)
    assert info.fps < 28
    r = export(info, [Cut(2, 8, (K,)), Cut(40, 46, (K,))], "F", tmp_path, True, True,
               lambda p: None, lambda: False)
    assert r.failures == [] and len(r.files) == 3


# I2
@pytest.mark.parametrize("gap", [2.0, 9.0])
def test_truncated_file_is_partial(sample_video, monkeypatch, gap):
    v = sample_video()
    fast = v.with_name("fast.mp4")
    subprocess.run([str(find_tool("ffmpeg")), "-v", "error", "-i", str(v), "-c", "copy",
                    "-movflags", "+faststart", str(fast)], check=True)
    data = fast.read_bytes()
    fast.write_bytes(data[:len(data) // 2])
    monkeypatch.setattr(amod, "keyframe_gap", lambda *a: gap)
    r = analyze(probe(fast), options(), NoText(), lambda p: None, lambda: False)
    assert r.completed is False and len(r.warnings) == 1


@pytest.mark.parametrize("gap", [2.0, 9.0])
def test_corrupt_middle_is_partial(sample_video, monkeypatch, gap):
    v = sample_video()
    data = bytearray(v.read_bytes())
    a = len(data) // 3
    data[a:a + len(data) // 4] = bytes(len(data) // 4)
    v.write_bytes(data)
    monkeypatch.setattr(amod, "keyframe_gap", lambda *a: gap)
    r = analyze(probe(v), options(), NoText(), lambda p: None, lambda: False)
    assert r.completed is False and len(r.warnings) == 1


@pytest.mark.parametrize("gap", [2.0, 9.0])
def test_good_file_is_complete(sample_video, monkeypatch, gap):
    monkeypatch.setattr(amod, "keyframe_gap", lambda *a: gap)
    r = analyze(probe(sample_video()), options(), NoText(), lambda p: None, lambda: False)
    assert r.completed and r.warnings == []


# I3
@pytest.mark.parametrize("name", ["vox", "sos", "zoo", "xo"])
def test_names_whose_case_ocr_confuses(name):
    def box(text, x):
        return TextBox(text, x, 44, 7 * len(text), 9, 1.0)

    assert [(n.killer, n.target) for n in group_lines([box(name, 48), box("MUSO", 160)])] == [
        (name, "MUSO")]
    assert [(n.killer, n.target) for n in group_lines([box("ALECRIM", 48), box(name, 160)])] == [
        ("ALECRIM", name)]


def test_speech_is_still_ignored():
    boxes = [TextBox("ALECRIM", 48, 44, 49, 9, 1.0), TextBox("sumiu!!!", 319, 44, 60, 9, 1.0)]
    assert group_lines(boxes) == []


# I4
def test_tail_after_last_keyframe_is_sampled(sample_video):
    times = [t for t, _ in default_source(probe(sample_video()), options(end=13.5), False)]
    assert times[-1] >= 13.0 and times == sorted(set(times))


# I5
def line(target):
    return [("F", target, 100)]


def track(samples):
    t = Tracker()
    for time, seen in samples:
        t.add(time, seen)
    return [k.target for k in t.kills()]


@pytest.mark.parametrize("first, second", [("SHADOW", "SNOW"), ("PLAYER1", "PLAYER2")])
def test_sequential_similar_victims(first, second):
    samples = [(t, line(first)) for t in (0, 2, 4, 6, 8)] + [(10, []), (12, [])]
    samples += [(t, line(second)) for t in (14, 16, 18)]
    assert track(samples) == [first, second]


def test_same_victim_killed_again_after_line_left():
    samples = [(t, line("MUSO")) for t in (0, 2, 4, 6, 8)] + [(10, []), (12, [])]
    samples += [(t, line("MUSO")) for t in (14, 16)]
    assert track(samples) == ["MUSO", "MUSO"]


def test_line_hidden_for_a_moment_is_the_same_kill():
    assert track([(0, line("MUSO")), (2, []), (4, line("MUSO")), (6, line("MUSO"))]) == ["MUSO"]


def test_line_frozen_on_screen_is_the_same_kill():
    assert track([(t, line("MUSO")) for t in range(0, 40, 2)]) == ["MUSO"]


# I6
def test_refine_ignores_a_similar_line(monkeypatch):
    def image(v):
        return np.full((20, 40, 3), v, np.uint8)

    class Reader:
        def read(self, img):
            shown = {1: ["PLAYER1"], 2: ["PLAYER1", "PLAYER2"]}[int(img[0, 0, 0] > 100) + 1]
            return [TextBox(t, x, 10 + 30 * n, 60, 9, 1.0) for n, target in enumerate(shown)
                    for t, x in (("ALECRIM", 10), (target, 150))]

    def crops(info, region, start, end, fps, gpu):
        for t in np.arange(start, end, 0.25):
            yield float(t), image(200 if t >= 5.5 else 50)

    monkeypatch.setattr(amod, "iter_crops", crops)
    frames = [(2, image(50)), (4, image(50)), (6, image(200)), (8, image(200))]
    r = analyze(None, options(), Reader(), lambda p: None, lambda: False,
                source=lambda *a: iter(frames))
    assert [(k.target, k.time) for k in r.kills] == [("PLAYER1", 2), ("PLAYER2", 5.5)]


# I7
def test_project_never_replaces_the_video(sample_video, capsys):
    v = sample_video()
    before = v.read_bytes()
    args = ["analyze", str(v), "--name", "F", "--region", "0,0,1,1", "--project", str(v)]
    assert main(args) == 1 and v.read_bytes() == before
    with pytest.raises(MediaError):
        save_project(v, probe(v), options(), Result([], True, [], []))
    assert v.read_bytes() == before


def test_project_never_replaces_another_file(sample_video, tmp_path):
    other = tmp_path / "notas.txt"
    other.write_text("importante", encoding="utf-8")
    args = ["analyze", str(sample_video()), "--name", "F", "--region", "0,0,1,1",
            "--project", str(other)]
    assert main(args) == 1 and other.read_text(encoding="utf-8") == "importante"


def test_bad_project_folder_is_found_before_analysis(sample_video, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "analyze", lambda *a: pytest.fail("não deve analisar"))
    args = ["analyze", str(sample_video()), "--name", "F", "--region", "0,0,1,1",
            "--project", str(tmp_path / "nada" / "p.json")]
    assert main(args) == 1


def test_project_can_be_saved_again(sample_video, tmp_path):
    p, info = tmp_path / "p.json", probe(sample_video())
    save_project(p, info, options(), Result([K], True, [], []))
    save_project(p, info, options(), Result([], True, [], []))
    assert load_project(p)[2].kills == []


# M5, reclassificado como importante
def test_interrupt_keeps_kills(sample_video, tmp_path, monkeypatch, capsys):
    def fake(info, opts, reader, progress, cancelled):
        assert not cancelled()
        signal.raise_signal(signal.SIGINT)
        assert cancelled()
        return Result([K], False, [], [])

    monkeypatch.setattr(cli, "analyze", fake)
    p = tmp_path / "p.json"
    handler = signal.getsignal(signal.SIGINT)
    assert main(["analyze", str(sample_video()), "--name", "F", "--region", "0,0,1,1",
                 "--project", str(p)]) == 0
    assert signal.getsignal(signal.SIGINT) == handler
    assert load_project(p)[2].kills == [K]
    assert "Contagem parcial" in capsys.readouterr().out
