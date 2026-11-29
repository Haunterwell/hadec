import numpy as np
import pytest

from hadec import frames
from hadec.frames import changed, gpu_works, iter_crops
from hadec.media import MediaError, probe
from hadec.models import Region


def test_times_and_shape(sample_video):
    info = probe(sample_video())
    got = list(iter_crops(info, Region(0, .2, .25, .2), 10, 14))
    assert [round(t, 1) for t, _ in got] == [10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5]
    assert got[0][1].shape == (144, 320, 3)


def test_content_matches_requested_time(sample_video):
    info = probe(sample_video())
    r = Region(0, 0, 1, 1)
    direct = next(iter_crops(info, r, 12, 13))[1]
    walked = [f for t, f in iter_crops(info, r, 10, 13) if abs(t - 12) < .01][0]
    assert np.abs(direct.astype(int) - walked).mean() < 1


def test_closing_early_stops_ffmpeg(sample_video, monkeypatch):
    made = []
    real = frames.subprocess.Popen

    def spy(*a, **k):
        made.append(real(*a, **k))
        return made[-1]

    monkeypatch.setattr(frames.subprocess, "Popen", spy)
    it = iter_crops(probe(sample_video()), Region(0, 0, 1, 1), 0, 30)
    next(it)
    it.close()
    assert made[0].poll() is not None


def test_failure_raises_media_error(sample_video):
    info = probe(sample_video())
    info.path.write_bytes(b"corrompido")
    with pytest.raises(MediaError):
        list(iter_crops(info, Region(0, 0, 1, 1), 0, 5))


def test_changed():
    a = np.zeros((50, 100, 3), np.uint8)
    b = a.copy()
    b[10:20, 10:60] = 255
    assert changed(None, a) and not changed(a, a) and changed(a, b)


def test_small_noise_is_not_change():
    a = np.full((50, 100, 3), 100, np.uint8)
    noise = np.random.default_rng(1).integers(-4, 5, a.shape)
    assert not changed(a, (a + noise).astype(np.uint8))


def test_gpu_and_cpu_agree(sample_video):
    info = probe(sample_video())
    if not gpu_works(info):
        pytest.skip("sem decodificação por GPU")
    r = Region(0, .2, .25, .2)
    cpu = list(iter_crops(info, r, 10, 12))
    gpu = list(iter_crops(info, r, 10, 12, gpu=True))
    assert len(cpu) == len(gpu)
    assert all(np.abs(a[1].astype(int) - b[1]).mean() < 3 for a, b in zip(cpu, gpu))


def test_gpu_works_false_on_bad_file(sample_video):
    info = probe(sample_video())
    info.path.write_bytes(b"corrompido")
    assert gpu_works(info) is False
