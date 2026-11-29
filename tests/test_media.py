import pytest

from hadec.media import MediaError, find_tool, keyframe_at_or_before, probe


def test_probe(sample_video):
    i = probe(sample_video())
    assert (i.width, i.height, i.vcodec) == (1280, 720, "h264")
    assert abs(i.duration - 30) < 0.2 and i.acodec == "aac"
    assert abs(i.fps - 30) < 0.01


def test_probe_without_audio(sample_video):
    assert probe(sample_video(audio=False)).acodec is None


def test_probe_invalid(tmp_path):
    p = tmp_path / "x.mp4"
    p.write_bytes(b"nao e video")
    with pytest.raises(MediaError):
        probe(p)


def test_keyframe_never_after(sample_video):
    p = sample_video()
    for t in (0.0, 4.0, 5.3, 11.99):
        k = keyframe_at_or_before(p, t)
        assert k <= t + 0.001 and t - k < 2.05


def test_find_tool_prefers_environment(tmp_path, monkeypatch):
    exe = tmp_path / "ffmpeg.exe"
    exe.touch()
    monkeypatch.setenv("HADEC_FFMPEG_DIR", str(tmp_path))
    assert find_tool("ffmpeg") == exe


def test_find_tool_missing(monkeypatch):
    with pytest.raises(MediaError):
        find_tool("programa-que-nao-existe")
