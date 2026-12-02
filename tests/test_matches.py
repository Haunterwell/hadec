import pytest

from hadec.matches import CLOCK, CODE, parse_clock, parse_code, read_mark, same_code
from hadec.models import TextBox


@pytest.mark.parametrize("text, seconds", [
    ("15:17", 917), ("2:12", 132), ("0:00", 0), ("1:02:03", 3723),
    ("15.17", 917), ("1517", 917), ("15 17", 917), ("I5:l7", 917), ("O2:12", 132)])
def test_parse_clock(text, seconds):
    assert parse_clock(text) == seconds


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
