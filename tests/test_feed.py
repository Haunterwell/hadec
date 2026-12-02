import pytest

from hadec.feed import DEFAULT_IGNORED, FeedLine, group_lines, player_kill
from hadec.models import TextBox


def box(text, x, y, h=9):
    return TextBox(text, x, y, 7 * len(text), h, 1.0)


def pairs(*boxes):
    return [(line.killer, line.target) for line in group_lines(list(boxes))]


def test_screenshot_layout():
    assert pairs(
        box("TOMILHO", 32, 165), box("SALSINHA", 165, 165), box("813", 119, 179),
        box("CUMIN13", 33, 207), box("601", 106, 207), box("BOLSA DE ALMAS", 130, 208),
        box("ALECRIM", 35, 242), box("MUSO", 169, 242), box("816", 119, 256),
    ) == [("TOMILHO", "SALSINHA"), ("CUMIN13", "BOLSA DE ALMAS"), ("ALECRIM", "MUSO")]


def test_number_touching_objective_is_dropped():
    assert pairs(
        box("CUMIN13", 32, 57), TextBox("601", 103, 58, 28, 10, 1.0),
        box("BOLSA DE ALMAS", 128, 58),
    ) == [("CUMIN13", "BOLSA DE ALMAS")]


def test_speech_bubble_is_not_the_target():
    assert pairs(box("ALECRIM", 48, 44), box("Valeu", 319, 44)) == []
    assert pairs(
        box("ALECRIM", 48, 44), box("PAPAIA", 236, 44), box("sumiu!!!", 372, 44),
    ) == [("ALECRIM", "PAPAIA")]


def test_shop_items_are_not_targets():
    assert pairs(box("ALECRIM", 48, 44), box("Titanic Magazine", 236, 44)) == []


def test_digit_only_killer():
    assert pairs(box("12345", 48, 44), box("PAPAIA", 236, 44)) == [("12345", "PAPAIA")]


def test_name_without_case():
    assert pairs(box("プレイヤー", 48, 44), box("PAPAIA", 236, 44)) == [("プレイヤー", "PAPAIA")]


def test_nothing_read():
    assert group_lines([]) == []


def test_kill_death_objective():
    def k(killer, target, name):
        return player_kill(FeedLine(killer, target, 0), [name], 80, DEFAULT_IGNORED)

    assert k("ALECRIM", "MUSO", "alecrim") == 100
    assert k("MUSO", "ALECRIM", "ALECRIM") is None
    assert k("TOMILHO", "MUSO", "ALECRIM") is None
    for objective in ("BOLSA DE ALMAS", "B0LSA DEALMAS", "GUARDIAO", "JANDADOR",
                      "AFENDA FOI CAPTURADA!", "DEVOLVEL!"):
        assert k("CUMIN13", objective, "CUMIN13") is None


def test_split_nickname():
    assert pairs(box("O", 10, 50), box("JOGADOR", 20, 50), box("MUSO", 169, 50)) == [
        ("O JOGADOR", "MUSO")]


@pytest.mark.parametrize("target", [
    "BOLSA DE ALMAS", "GUARDIÃO", "ANDADOR", "A FENDA FOI CAPTURADA!", "DEVOLVEU!",
    "GUARDIÕES DA BASE", "GUARDIOES DA BASE", "SANTUÁRIO", "CHEFE DO MEIO", "PATRONO", "REVIVEU!"])
def test_structures_and_events_are_not_kills(target):
    line = FeedLine("ALECRIM", target, 0)
    assert player_kill(line, ["ALECRIM"], 80, DEFAULT_IGNORED) is None


@pytest.mark.parametrize("target", [
    "PAPAIA", "SR AÇAFRÃO", "BAUNILHA DOCE", "CEBOLINHA", "REPOLHUDO", "GENGIBRE", "CRAVO E CANELA",
    "DOUTORA HORTELÃ", "NOZ MOSCADA", "PIMENTÃO", "LOURINHO", "MANJERONA", "PATRICK", "SANTOS"])
def test_player_names_still_count(target):
    line = FeedLine("ALECRIM", target, 0)
    assert player_kill(line, ["ALECRIM"], 80, DEFAULT_IGNORED)


def test_best_player_wins():
    from hadec.feed import which_player
    line = FeedLine("ALECRIN", "MUSO", 0)
    assert which_player(line, [["ALECRIM"], ["ALECRIN"]], 80, [])[0] == 1
    assert which_player(FeedLine("ZZZ", "MUSO", 0), [["ALECRIM"]], 80, []) is None


def test_tie_goes_to_first():
    from hadec.feed import which_player
    got = which_player(FeedLine("PAPAIA", "X", 0), [["PAPAIA"], ["PAPAIA2", "PAPAIA"]], 80, [])
    assert got[0] == 0


def test_objective_is_not_a_player_kill():
    from hadec.feed import which_player
    assert which_player(FeedLine("ALECRIM", "BOLSA DE ALMAS", 0), [["ALECRIM"]], 80,
                        list(DEFAULT_IGNORED)) is None
