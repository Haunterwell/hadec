"""Separa as kills por partida lendo o relógio (ou o código) da partida."""

import re
from dataclasses import dataclass

from .models import Region, TextBox

CLOCK = "clock"
CODE = "code"

Mark = int | str  # segundos do relógio ou código da partida

_DIGIT = str.maketrans({"O": "0", "o": "0", "D": "0", "I": "1", "l": "1", "|": "1", "i": "1"})
_CODE_DIGITS = 6


@dataclass(frozen=True)
class MatchArea:
    kind: str
    region: Region


def parse_clock(text: str) -> int | None:
    s = text.translate(_DIGIT).strip()
    s = re.sub(r"(?<=\d)\s*[:.;,\s]\s*(?=\d)", ":", s)
    m = re.search(r"(?<!\d)(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?!\d)", s)
    if m:
        hours, minutes, secs = int(m[1] or 0), int(m[2]), int(m[3])
        if secs >= 60 or (m[1] and minutes >= 60):
            return None
        return hours * 3600 + minutes * 60 + secs
    m = re.fullmatch(r"(\d{1,2})(\d{2})", s)
    if m and int(m[2]) < 60:
        return int(m[1]) * 60 + int(m[2])
    return None


def parse_code(text: str) -> str | None:
    runs = re.findall(r"\d+", text)
    best = max(runs, key=len, default="")
    return best if len(best) >= _CODE_DIGITS else None


def same_code(a: str, b: str) -> bool:
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1


def read_mark(boxes: list[TextBox], kind: str) -> Mark | None:
    text = " ".join(b.text for b in sorted(boxes, key=lambda b: b.x))
    return parse_clock(text) if kind == CLOCK else parse_code(text)
