import pytest

from datetime import date

from hadec.cuts import (clip_name, free_dir, free_path, joined_name, match_folder, plan_cuts,
                        whole_name)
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


def test_match_folder_names():
    assert match_folder(1, date(2026, 12, 2), "pt") == "Partida 1 - 02-12-2026"
    assert match_folder(3, date(2026, 12, 2), "en") == "Match 3 - 2026-12-02"
    assert whole_name(2, "pt") == "Partida 2 - completa.mp4"
    assert whole_name(2, "en") == "Match 2 - full.mp4"


def test_free_dir(tmp_path):
    (tmp_path / "Partida 1 - 02-12-2026").mkdir()
    (tmp_path / "Partida 1 - 02-12-2026 (2)").mkdir()
    assert free_dir(tmp_path / "Partida 1 - 02-12-2026").name == "Partida 1 - 02-12-2026 (3)"
    assert free_dir(tmp_path / "Partida 2 - 02-12-2026").name == "Partida 2 - 02-12-2026"


def P(t, p="ALECRIM"):
    return Kill(float(t), p, "X", True, 3, 99.0, player=p)


def player_spans(items, d=600):
    from hadec.cuts import plan_player_cuts
    return {p: [(c.start, c.end, len(c.kills)) for c in cuts]
            for p, cuts in plan_player_cuts(items, d).items()}


def test_gap_30_joins_31_splits():
    got = player_spans([(P(10), 8, 4), (P(40), 8, 4), (P(71.5), 8, 4)])
    assert got == {"ALECRIM": [(2, 44, 2), (63.5, 75.5, 1)]}


def test_chain_of_three():
    assert player_spans([(P(60), 8, 4), (P(10), 8, 4), (P(35), 8, 4)]) == {"ALECRIM": [(2, 64, 3)]}


def test_players_never_join():
    got = player_spans([(P(11, "MUSO"), 8, 4), (P(10), 8, 4)])
    assert list(got) == ["ALECRIM", "MUSO"] and got == {"ALECRIM": [(2, 14, 1)], "MUSO": [(3, 15, 1)]}


def test_overlap_joins_same_player():
    assert player_spans([(P(100), 60, 60), (P(145), 60, 60)]) == {"ALECRIM": [(40, 205, 2)]}


def test_player_cut_limits():
    assert player_spans([(P(2), 8, 4), (P(598), 8, 4)]) == {"ALECRIM": [(0, 6, 1), (590, 600, 1)]}


def test_player_folder():
    from hadec.cuts import player_folder
    assert player_folder("A/B") == "A_B" and player_folder("..") == "jogador"
    assert player_folder("CON") == "CON_"


def test_player_cuts_join_any_overlap():
    from hadec.cuts import plan_player_cuts
    # 132 fica a mais de 30 s de 100, mas o "antes" longo de 140 volta até 100
    k = [Kill(t, "ALFA", "X", True, 5, 100, "ALFA") for t in (100.0, 132.0, 140.0)]
    cuts = plan_player_cuts([(k[0], 0, 5), (k[1], 0, 0), (k[2], 40, 0)], 600)["ALFA"]
    assert [(c.start, c.end, len(c.kills)) for c in cuts] == [(100.0, 140.0, 3)]
