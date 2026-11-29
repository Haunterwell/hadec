import numpy as np
import pytest

from hadec.frames import gpu_works, iter_crops, iter_keyframes
from hadec.media import MediaError, keyframe_gap, probe
from hadec.models import Region

FULL = Region(0, 0, 1, 1)


def test_gap(sample_video):
    assert abs(keyframe_gap(probe(sample_video()), 0, 30) - 2) < 0.1


def test_keyframe_times(sample_video):
    got = list(iter_keyframes(probe(sample_video()), FULL, 9, 15))
    assert [round(t, 1) for t, _ in got] == [10, 12, 14]


def test_first_frame_included(sample_video):
    got = list(iter_keyframes(probe(sample_video()), FULL, 0, 3))
    assert [round(t, 1) for t, _ in got] == [0, 2]


def test_keyframe_content(sample_video):
    info = probe(sample_video())
    key = [f for t, f in iter_keyframes(info, FULL, 9, 13) if abs(t - 12) < .1][0]
    direct = next(iter_crops(info, FULL, 12, 13))[1]
    assert np.abs(key.astype(int) - direct).mean() < 1


def test_gpu_keyframes_agree(sample_video):
    info = probe(sample_video())
    if not gpu_works(info):
        pytest.skip("sem decodificação por GPU")
    cpu = list(iter_keyframes(info, FULL, 9, 15))
    gpu = list(iter_keyframes(info, FULL, 9, 15, gpu=True))
    assert [round(t, 1) for t, _ in gpu] == [round(t, 1) for t, _ in cpu]


def test_failure(sample_video):
    info = probe(sample_video())
    info.path.write_bytes(b"corrompido")
    with pytest.raises(MediaError):
        list(iter_keyframes(info, FULL, 0, 5))
