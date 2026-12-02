import pytest

from hadec.matches import (CLOCK, CODE, MatchArea, find_matches, parse_clock, parse_code, read_mark,
                           same_code, video_look)
from hadec.media import probe
from hadec.models import Region, TextBox


@pytest.mark.parametrize("text, seconds", [
    ("15:17", 917), ("2:12", 132), ("0:00", 0), ("1:02:03", 3723),
    ("15.17", 917), ("1517", 917), ("15 17", 917), ("I5:l7", 917), ("O2:12", 132)])
def test_parse_clock(text, seconds):
    assert parse_clock(text) == seconds


def test_parse_clock_split_digit_is_not_hours():
    assert parse_clock("1 5:17") == 917


@pytest.mark.parametrize("text", ["", "ALMAS", "15:77", "99999", "12", "1:75:00"])
def test_parse_clock_rejects(text):
    assert parse_clock(text) is None


def test_parse_code_takes_longest_digits():
    assert parse_code("PARTIDA: 1977254 v3") == "1977254"
    assert parse_code("ID 12345") is None
    assert parse_code("") is None


def test_same_code_allows_one_wrong_digit():
    assert same_code("1977254", "1977254")
    assert same_code("1977254", "1977284")
    assert not same_code("1977254", "1971284")
    assert not same_code("1977254", "19772540")


def test_read_mark_joins_boxes_left_to_right():
    boxes = [TextBox("17", 0.6, 0, 0.3, 1, 0.9), TextBox("15:", 0.1, 0, 0.4, 1, 0.9)]
    assert read_mark(boxes, CLOCK) == 917
    assert read_mark([TextBox("PARTIDA: 1977254", 0, 0, 1, 1, 0.9)], CODE) == "1977254"
    assert read_mark([], CLOCK) is None


def fake_clock(*games, pause=None, holes=(), wrong=None):
    """games: (início, fim) na VOD. pause=(instante, duração) congela o relógio.

    holes: instantes sem leitura. wrong: {instante: leitura errada}.
    """
    holes = set(holes)

    def look(t):
        if int(t) in holes:
            return None
        if wrong and int(t) in wrong:
            return wrong[int(t)]
        for start, end in games:
            if start <= t <= end:
                clock = t - start
                if pause and t > pause[0]:
                    clock -= min(t - pause[0], pause[1])
                return int(clock)
        return None
    return look


def fake_code(*games, typo_at=None):
    def look(t):
        for start, end, code in games:
            if start <= t <= end:
                if typo_at is not None and int(t) == typo_at:
                    return code[:-1] + str((int(code[-1]) + 1) % 10)
                return code
        return None
    return look


def test_two_games_two_matches():
    look = fake_clock((100, 1900), (2200, 4000))
    m = find_matches([500, 900, 2500, 3900], look, CLOCK, 5000)
    assert [x.members for x in m] == [(0, 1), (2, 3)]
    assert [x.number for x in m] == [1, 2]
    assert abs(m[0].start - 100) <= 1 and abs(m[0].end - 1900) <= 1
    assert abs(m[1].start - 2200) <= 1 and abs(m[1].end - 4000) <= 1


def test_kills_out_of_order_keep_their_indexes():
    look = fake_clock((100, 1900), (2200, 4000))
    m = find_matches([2500, 500], look, CLOCK, 5000)
    assert [x.members for x in m] == [(1,), (0,)]


def test_pause_keeps_one_match():
    look = fake_clock((100, 2500), pause=(1000, 240))
    m = find_matches([500, 2000], look, CLOCK, 3000)
    assert len(m) == 1 and abs(m[0].end - 2500) <= 1


def test_kill_without_clock_goes_to_containing_match():
    look = fake_clock((100, 1900), (2200, 4000), holes=[2499, 2500, 2501])
    m = find_matches([500, 2500, 3000], look, CLOCK, 5000)
    assert [x.members for x in m] == [(0,), (1, 2)]


def test_kill_outside_every_match_goes_to_previous():
    look = fake_clock((100, 1900), (2200, 4000))
    m = find_matches([500, 2000, 3000], look, CLOCK, 5000)
    assert [x.members for x in m] == [(0, 1), (2,)]


def test_single_bad_read_does_not_end_match():
    look = fake_clock((100, 1900), holes=[1800])
    m = find_matches([500, 1500], look, CLOCK, 3000)
    assert abs(m[0].end - 1900) <= 1


def test_short_lobby_bounds_do_not_overlap():
    look = fake_clock((0, 1800), (1830, 3600))
    m = find_matches([1700, 1900], look, CLOCK, 3600)
    assert len(m) == 2 and m[0].end <= m[1].start
    assert abs(m[0].end - 1800) <= 1 and abs(m[1].start - 1830) <= 1


def test_match_running_until_the_end_of_the_video():
    m = find_matches([500], fake_clock((100, 9999)), CLOCK, 3000)
    assert m[0].end == 3000


def test_no_clock_anywhere_returns_empty():
    assert find_matches([10, 20], lambda t: None, CLOCK, 100) == []


def test_code_groups_by_code_with_one_wrong_digit():
    look = fake_code((0, 1000, "1977254"), (1200, 2000, "1980001"), typo_at=500)
    m = find_matches([300, 500, 1500], look, CODE, 2500)
    assert [x.members for x in m] == [(0, 1), (2,)]
    assert abs(m[0].end - 1000) <= 1 and abs(m[1].start - 1200) <= 1


def test_cancel_returns_empty():
    look = fake_clock((100, 1900))
    assert find_matches([500], look, CLOCK, 3000, cancelled=lambda: True) == []


def test_video_look_reads_the_marked_area(sample_video):
    info = probe(sample_video())
    seen = []

    class Reader:
        def read(self, image):
            seen.append(image.shape)
            return [TextBox("15:17", 0, 0, 1, 1, 0.9)]

    look = video_look(info, MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1)), Reader())
    assert look(5.0) == 917
    assert seen == [(72, 256, 3)]


def test_video_look_past_the_end_is_no_mark(sample_video):
    info = probe(sample_video())

    class Reader:
        def read(self, image):
            return [TextBox("15:17", 0, 0, 1, 1, 0.9)]

    assert video_look(info, MatchArea(CLOCK, Region(0, 0, 1, 1)), Reader())(500.0) is None


def test_hidden_clock_after_last_kill_keeps_the_end():
    # loja ou tela de morte escondem o relógio por quase um minuto
    look = fake_clock((100, 1900), holes=range(1325, 1376))
    m = find_matches([500, 1300], look, CLOCK, 3000)
    assert abs(m[0].end - 1900) <= 1


def test_hidden_clock_before_first_kill_keeps_the_start():
    look = fake_clock((100, 1900), holes=[*range(95, 106), *range(1380, 1461)])
    m = find_matches([1500], look, CLOCK, 3000)
    assert 100 <= m[0].start <= 107  # o relógio só aparece depois do buraco de 95 a 105 s


def test_one_wrong_reading_at_a_kill_does_not_split_the_match():
    look = fake_clock((100, 1900), wrong={800: 2500})
    m = find_matches([400, 800, 1200, 1300], look, CLOCK, 3000)
    assert [x.members for x in m] == [(0, 1, 2, 3)]


def test_one_wrong_reading_in_the_search_does_not_move_the_end():
    look = fake_clock((100, 1900), wrong={1895: 5})  # cai no meio da busca binária
    m = find_matches([500], look, CLOCK, 3000)
    assert abs(m[0].end - 1900) <= 1
