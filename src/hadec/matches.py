"""Separa as kills por partida lendo o relógio (ou o código) da partida."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from .frames import cut_out, grab_frame
from .media import MediaError
from .models import Region, TextBox, VideoInfo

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
    s = re.sub(r"\s*:\s*", ":", s)
    if ":" in s:  # com dois-pontos, um espaço entre algarismos é só um algarismo partido
        s = re.sub(r"(?<=\d)\s+(?=\d)", "", s)
    else:
        s = re.sub(r"(?<=\d)\s*[.;,\s]\s*(?=\d)", ":", s)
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


_SAME_START = 300.0  # pausas mudam o início estimado; partidas reais ficam bem mais longe
_STEP = 30.0
_PRECISION = 1.0
_QUIET = 3  # passos a mais sem leitura antes de dar a partida por encerrada (loja, morte)
_RECHECK = 2.0

_IN, _NONE, _OTHER = "in", "none", "other"


@dataclass(frozen=True)
class Match:
    number: int
    start: float
    end: float
    members: tuple[int, ...]  # índices na lista de tempos recebida


class _Stop(Exception):
    pass


def find_matches(times: list[float], look: Callable[[float], Mark | None], kind: str,
                 duration: float, cancelled: Callable[[], bool] = lambda: False) -> list[Match]:
    """Agrupa as kills por partida e acha o início e o fim de cada uma.

    `look(t)` lê a área da partida no instante t. Devolve [] se nada foi lido ou se cancelou.
    """
    def read(t: float) -> Mark | None:
        if cancelled():
            raise _Stop
        return look(min(max(0.0, t), duration))

    try:
        return _find(times, read, kind, duration)
    except _Stop:
        return []


def _key(kind: str, t: float, mark: Mark) -> Mark | float:
    """O que identifica a partida: o início estimado (relógio) ou o código."""
    return t - mark if kind == CLOCK else mark


def _same(kind: str, a, b) -> bool:
    return abs(a - b) <= _SAME_START if kind == CLOCK else same_code(a, b)


def _find(times, read, kind, duration) -> list[Match]:
    order = sorted(range(len(times)), key=lambda i: times[i])
    keys: dict[int, Mark | float] = {}
    for i in order:
        for t in (times[i], times[i] + 1, times[i] - 1):
            mark = read(t)
            if isinstance(mark, int if kind == CLOCK else str):
                keys[i] = _key(kind, t, mark)
                break

    def key_at(t: float):
        mark = read(t)
        return _key(kind, t, mark) if isinstance(mark, int if kind == CLOCK else str) else None

    groups: list[list[int]] = []
    for i in order:
        if i not in keys:
            continue
        if groups and not _same(kind, keys[groups[-1][-1]], keys[i]):
            # uma leitura errada não pode abrir outra partida: confere em outro instante
            again = key_at(times[i] + _RECHECK)
            if again is None:
                again = key_at(times[i] - _RECHECK)
            if again is not None and _same(kind, keys[groups[-1][-1]], again):
                keys[i] = again
            elif again is None or not _same(kind, keys[i], again):
                del keys[i]
                continue
        if groups and _same(kind, keys[groups[-1][-1]], keys[i]):
            groups[-1].append(i)
        else:
            groups.append([i])
    if not groups:
        return []

    def inside(key) -> Callable[[float], str]:
        def check(x: float) -> str:
            found = key_at(x)
            if found is None:
                return _NONE
            return _IN if _same(kind, key, found) else _OTHER
        return check

    bounds = []
    left = 0.0
    for n, group in enumerate(groups):
        first, last = times[group[0]], times[group[-1]]
        right = times[groups[n + 1][0]] if n + 1 < len(groups) else duration
        same_first = inside(keys[group[0]])
        begin = first
        if kind == CLOCK:
            guess = max(left, min(first, keys[group[0]]))
            if same_first(guess) == _IN:
                begin = guess
        start = _edge(begin, left, same_first)
        end = _edge(last, right, inside(keys[group[-1]]))
        bounds.append((start, end))
        left = end

    members = [list(g) for g in groups]
    for i in order:
        if i in keys:
            continue
        t = times[i]
        home = next((n for n, (s, e) in enumerate(bounds) if s <= t <= e), None)
        if home is None:
            before = [n for n, (s, _) in enumerate(bounds) if s <= t]
            home = before[-1] if before else 0
        members[home].append(i)
    return [Match(n + 1, s, e, tuple(sorted(members[n], key=lambda i: times[i])))
            for n, (s, e) in enumerate(bounds)]


def _edge(good: float, limit: float, state: Callable[[float], str]) -> float:
    """Anda de `good` (dentro da partida) até `limit` e devolve o último instante dentro.

    Outra partida lida encerra na hora (conferida 1 s depois); sem leitura, só depois de
    vários passos seguidos, porque a loja e a tela de morte escondem o relógio.
    """
    way = 1.0 if limit >= good else -1.0

    def clamp(x: float) -> float:
        return min(x, limit) if way > 0 else max(x, limit)

    def inside(x: float) -> bool:
        if state(x) == _IN:
            return True
        again = clamp(x + way * _PRECISION)
        return again != x and state(again) == _IN

    while True:
        step = clamp(good + way * _STEP)
        if step == good:
            return good
        seen = state(step)
        if seen == _IN:
            good = step
            continue
        if seen == _OTHER:
            again = clamp(step + way * _PRECISION)
            if again != step and state(again) == _IN:
                good = again
                continue
        else:
            later = [clamp(step + way * _STEP * k) for k in range(1, _QUIET + 1)]
            back = next((x for x in dict.fromkeys(later) if x != step and state(x) == _IN), None)
            if back is not None:
                good = back
                continue
        bad = step
        break
    while abs(bad - good) > _PRECISION:
        middle = (good + bad) / 2
        if inside(middle):
            good = middle
        else:
            bad = middle
    return good


def video_look(info: VideoInfo, area: MatchArea, reader) -> Callable[[float], Mark | None]:
    """Lê a área da partida em um quadro do vídeo; quadro que não abre conta como sem leitura."""
    def look(t: float) -> Mark | None:
        if t > info.duration:
            return None
        try:
            image = grab_frame(info, t)
        except MediaError:
            return None
        return read_mark(reader.read(cut_out(image, area.region, info)), area.kind)
    return look
