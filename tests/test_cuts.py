import pytest

from hadec.cuts import clip_name, free_path, joined_name, plan_cuts
from hadec.models import Kill


def K(t, target="MUSO"):
    return Kill(t, "ALECRIM", target, True, 5, 100)


def spans(items, merge=True, d=100):
    return [(c.start, c.end, len(c.kills)) for c in plan_cuts(items, d, merge)]


def test_spans():
    assert spans([(K(20), 8, 4)]) == [(12, 24, 1)]
    assert spans([(K(3), 8, 4), (K(98), 8, 4)]) == [(0, 7, 1), (90, 100, 1)]
    assert spans([(K(20), 8, 4), (K(30), 8, 4)]) == [(12, 34, 2)]
    assert spans([(K(20), 8, 4), (K(32), 8, 4)]) == [(12, 36, 2)]
    assert spans([(K(20), 8, 4), (K(30), 8, 4)], merge=False) == [(12, 24, 1), (22, 34, 1)]
    assert spans([]) == []


def test_order_and_nested():
    assert spans([(K(40), 2, 2), (K(20), 8, 30)]) == [(12, 50, 2)]


def test_limits():
    for before, after in ((61, 4), (-1, 4), (8, 60.5), (8, -0.5)):
        with pytest.raises(ValueError):
            plan_cuts([(K(20), before, after)], 100, True)


def test_file_names(tmp_path):
    def cut(*times, target="MUSO"):
        return plan_cuts([(K(t, target), 8, 4) for t in times], 9999, True)[0]

    assert clip_name("ALECRIM", 1, cut(5452)) == "ALECRIM_01_01h30m52s_MUSO.mp4"
    assert clip_name("A/B?", 2, cut(20, 21)) == "A_B__02_00h00m20s_2kills.mp4"
    assert clip_name("X", 1, cut(20, target="a:b. ")) == "X_01_00h00m20s_a_b.mp4"
    assert joined_name("ALECRIM") == "ALECRIM_todas.mp4"
    assert joined_name("CON") == "CON__todas.mp4"
    assert joined_name("...") == "jogador_todas.mp4"
    assert len(clip_name("N" * 300, 1, cut(20, target="V" * 300))) < 160
    p = tmp_path / "a.mp4"
    p.touch()
    assert free_path(p).name == "a (2).mp4"
    (tmp_path / "a (2).mp4").touch()
    assert free_path(p).name == "a (3).mp4"
    assert free_path(tmp_path / "b.mp4").name == "b.mp4"
