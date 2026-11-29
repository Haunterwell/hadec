"""Comparação de nomes tolerante a erros de leitura."""

import unicodedata

from rapidfuzz import fuzz

DEFAULT_TOLERANCE = 80.0
STRONG = 90.0
SAME_TARGET = 60.0


def normalize(s: str) -> str:
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def similarity(a: str, b: str) -> float:
    a, b = normalize(a), normalize(b)
    return fuzz.ratio(a, b) if a and b else 0.0


def best_match(text: str, names: list[str]) -> float:
    return max((similarity(text, n) for n in names), default=0.0)
