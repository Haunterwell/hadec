import hashlib
import subprocess

import pytest

from hadec import export as mod
from hadec.cuts import Cut
from hadec.export import export, real_start
from hadec.media import MediaError, ffprobe_json, find_tool, probe
from hadec.models import Kill

K = Kill(6.0, "ALECRIM", "MUSO", True, 5, 100)


def cut(a, b):
    return Cut(a, b, (K,))


def go(video, cuts, folder, clips=True, joined=False, cancelled=lambda: False):
    folder.mkdir(parents=True, exist_ok=True)
    return export(probe(video), cuts, "ALECRIM", folder, clips, joined, lambda p: None, cancelled)


def hashes(path):
    data = ffprobe_json(path, "-select_streams", "v:0", "-show_packets",
                        "-show_data_hash", "sha256")
    return [p["data_hash"] for p in data["packets"]]


def decodes(path):
    r = subprocess.run([str(find_tool("ffmpeg")), "-v", "error", "-i", str(path),
                        "-f", "null", "-"], capture_output=True)
    return r.returncode == 0 and not r.stderr


def test_lossless(sample_video, tmp_path):
    v = sample_video()
    clip = go(v, [cut(5.3, 11)], tmp_path / "o").files[0]
    source, got = hashes(v), hashes(clip)
    start = source.index(got[0])
    assert len(got) > 100 and source[start:start + len(got)] == got


def test_covers_request(sample_video, tmp_path):
    v = sample_video()
    r = go(v, [cut(5.3, 11)], tmp_path / "o")
    a, b = probe(v), probe(r.files[0])
    assert abs(real_start(a, cut(5.3, 11)) - 4) < 0.05
    assert 6.9 <= b.duration < 7.5
    assert (a.vcodec, a.width, a.height, a.acodec) == (b.vcodec, b.width, b.height, b.acodec)
    assert abs(a.fps - b.fps) < 0.5
    assert decodes(r.files[0]) and r.failures == [] and r.warnings == []


def test_exact_keyframe_start(sample_video, tmp_path):
    v = sample_video()
    clip = go(v, [cut(4, 8)], tmp_path / "o").files[0]
    assert 4 <= probe(clip).duration < 4.5


def test_whole_video_edges(sample_video, tmp_path):
    v = sample_video()
    r = go(v, [cut(0, 3), cut(27, probe(v).duration)], tmp_path / "o")
    assert len(r.files) == 2 and r.failures == []


def test_source_untouched(sample_video, tmp_path):
    v = sample_video()
    before = hashlib.sha256(v.read_bytes()).hexdigest()
    go(v, [cut(5, 8)], tmp_path / "o", joined=True)
    assert hashlib.sha256(v.read_bytes()).hexdigest() == before


def test_joined(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], tmp_path / "o", clips=False, joined=True)
    assert [f.name for f in r.files] == ["ALECRIM_todas.mp4"]
    assert abs(probe(r.files[0]).duration - 7) < 0.3 and decodes(r.files[0])


def test_joined_merges_after_keyframe(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(5.5, 8)], tmp_path / "o", clips=False, joined=True)
    assert abs(probe(r.files[0]).duration - 6) < 0.2


def test_both(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], tmp_path / "o", joined=True)
    assert len(r.files) == 3


def test_no_audio(sample_video, tmp_path):
    r = go(sample_video(audio=False), [cut(2, 5), cut(14, 18)], tmp_path / "o", joined=True)
    assert len(r.files) == 3 and r.failures == []


def test_odd_paths(sample_video, tmp_path):
    v = sample_video(name="vídeo d'água 100%.mp4")
    r = go(v, [cut(2, 5), cut(14, 18)], tmp_path / "São Paulo d'Ávila", joined=True)
    assert len(r.files) == 3 and r.failures == [] and all(f.exists() for f in r.files)


def test_never_overwrites(sample_video, tmp_path):
    v, o = sample_video(), tmp_path / "o"
    first = go(v, [cut(2, 5)], o).files[0]
    content = first.read_bytes()
    second = go(v, [cut(2, 5)], o).files[0]
    assert second.stem.endswith(" (2)") and first.read_bytes() == content


def test_one_failure_continues(sample_video, tmp_path, monkeypatch):
    real, calls = mod._copy, []

    def flaky(*a):
        calls.append(a)
        if len(calls) == 1:
            raise MediaError("falhou")
        return real(*a)

    monkeypatch.setattr(mod, "_copy", flaky)
    o = tmp_path / "o"
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], o)
    assert len(r.files) == 1 and len(r.failures) == 1 and "falhou" in str(r.failures[0][1])
    assert [p.name for p in o.iterdir()] == [r.files[0].name]


def test_low_disk_space(sample_video, tmp_path, monkeypatch):
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda p: (10, 10, 1000))
    o = tmp_path / "o"
    with pytest.raises(MediaError):
        go(sample_video(), [cut(2, 5)], o)
    assert list(o.iterdir()) == []


def test_missing_folder(sample_video, tmp_path):
    with pytest.raises(MediaError):
        export(probe(sample_video()), [cut(2, 5)], "F", tmp_path / "nada", True, False,
               lambda p: None, lambda: False)


def test_cancel_leaves_no_temporary(sample_video, tmp_path):
    o = tmp_path / "o"
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], o, joined=True,
           cancelled=lambda: any(o.glob("*.mp4")))
    assert len(r.files) == 1 and [p.name for p in o.iterdir()] == [r.files[0].name]


def test_not_16_9_warns(sample_video, tmp_path):
    r = go(sample_video(size="640x480"), [cut(2, 5)], tmp_path / "o")
    out = probe(r.files[0])
    assert len(r.warnings) == 1 and (out.width, out.height) == (640, 480)


def test_truncated_output_is_a_failure(sample_video, tmp_path):
    r = go(sample_video(), [cut(28, 45)], tmp_path / "o")
    assert r.files == [] and len(r.failures) == 1
