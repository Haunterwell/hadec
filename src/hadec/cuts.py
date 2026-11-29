"""Calcula os intervalos dos cortes e os nomes dos arquivos."""

import re
from dataclasses import dataclass
from pathlib import Path

from .models import Kill

MAX_SECONDS = 60.0
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"{n}{i}" for n in ("COM", "LPT") for i in range(1, 10))}


@dataclass(frozen=True)
class Cut:
    start: float
    end: float
    kills: tuple[Kill, ...]


def plan_cuts(items: list[tuple[Kill, float, float]], duration: float, merge: bool) -> list[Cut]:
    cuts = []
    for kill, before, after in items:
        if not (0 <= before <= MAX_SECONDS and 0 <= after <= MAX_SECONDS):
            raise ValueError("os segundos devem ficar entre 0 e 60")
        cuts.append(Cut(max(0.0, kill.time - before), min(duration, kill.time + after), (kill,)))
    cuts.sort(key=lambda c: (c.start, c.end))
    return merge_cuts(cuts) if merge else cuts


def merge_cuts(cuts: list[Cut]) -> list[Cut]:
    merged: list[Cut] = []
    for c in sorted(cuts, key=lambda c: c.start):
        if merged and c.start <= merged[-1].end:
            last = merged[-1]
            kills = tuple(sorted(last.kills + c.kills, key=lambda k: k.time))
            merged[-1] = Cut(last.start, max(last.end, c.end), kills)
        else:
            merged.append(c)
    return merged


def _safe(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")[:50].strip(" .")
    return f"{text}_" if text.upper() in _RESERVED else text


def clip_name(player: str, index: int, cut: Cut) -> str:
    seconds = int(cut.kills[0].time)
    clock = f"{seconds // 3600:02}h{seconds // 60 % 60:02}m{seconds % 60:02}s"
    what = _safe(cut.kills[0].target) if len(cut.kills) == 1 else f"{len(cut.kills)}kills"
    return f"{_safe(player) or 'jogador'}_{index:02}_{clock}_{what or 'kill'}.mp4"


def joined_name(player: str) -> str:
    return f"{_safe(player) or 'jogador'}_todas.mp4"


def free_path(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate
