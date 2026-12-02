"""Calcula os intervalos dos cortes e os nomes dos arquivos."""

import re
import string
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .models import Kill

MAX_SECONDS = 60.0
CHAMPIONSHIP_GAP = 30.0  # kills do mesmo jogador até este intervalo viram um clipe
DEFAULT_PATTERN = "{jogador}_{n}_{tempo}_{vitima}"
_FIELDS = {"jogador", "n", "tempo", "vitima"}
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


def plan_player_cuts(items: list[tuple[Kill, float, float]], duration: float,
                     gap: float = CHAMPIONSHIP_GAP) -> dict[str, list[Cut]]:
    """Cortes do Campeonato: por jogador, juntando kills seguidas a até `gap` segundos.

    Clipes do mesmo jogador que se sobrepõem também se juntam; jogadores diferentes nunca.
    """
    for _, before, after in items:
        if not (0 <= before <= MAX_SECONDS and 0 <= after <= MAX_SECONDS):
            raise ValueError("os segundos devem ficar entre 0 e 60")
    result: dict[str, list[Cut]] = {}
    last: dict[str, Kill] = {}
    for kill, before, after in sorted(items, key=lambda i: i[0].time):
        start, end = max(0.0, kill.time - before), min(duration, kill.time + after)
        cuts = result.setdefault(kill.player, [])
        if cuts and (kill.time - last[kill.player].time <= gap or start <= cuts[-1].end):
            c = cuts[-1]
            cuts[-1] = Cut(min(c.start, start), max(c.end, end), (*c.kills, kill))
        else:
            cuts.append(Cut(start, end, (kill,)))
        last[kill.player] = kill
    # um "antes" longo pode fazer um corte voltar sobre um anterior do mesmo jogador
    return {player: merge_cuts(cuts) for player, cuts in result.items()}


def player_folder(player: str) -> str:
    """Nome da pasta de um jogador."""
    return safe_name(player) or "jogador"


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


def safe_name(text: str, limit: int = 50) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")[:limit].strip(" .")
    return f"{text}_" if text.upper() in _RESERVED else text


def valid_pattern(pattern: str) -> bool:
    try:
        parts = list(string.Formatter().parse(pattern))
    except ValueError:
        return False
    names = {name for _, name, _, _ in parts if name is not None}
    plain = all(not spec and not conversion for _, name, spec, conversion in parts
                if name is not None)
    return plain and "n" in names and names <= _FIELDS


def clip_name(player: str, index: int, cut: Cut, pattern: str = DEFAULT_PATTERN) -> str:
    seconds = int(cut.kills[0].time)
    clock = f"{seconds // 3600:02}h{seconds // 60 % 60:02}m{seconds % 60:02}s"
    if len(cut.kills) > 1:
        what = f"{len(cut.kills)}kills"
    else:
        what = safe_name(cut.kills[0].target) or ("kill" if cut.kills[0].target else "manual")
    name = (pattern if valid_pattern(pattern) else DEFAULT_PATTERN).format(
        jogador=safe_name(player) or "jogador", n=f"{index:02}", tempo=clock, vitima=what)
    return f"{safe_name(name, 150)}.mp4"


def joined_name(player: str) -> str:
    return f"{safe_name(player) or 'jogador'}_todas.mp4"


def free_path(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def match_folder(number: int, day: date, language: str) -> str:
    if language == "en":
        return f"Match {number} - {day:%Y-%m-%d}"
    return f"Partida {number} - {day:%d-%m-%Y}"


def whole_name(number: int, language: str) -> str:
    return f"Match {number} - full.mp4" if language == "en" else f"Partida {number} - completa.mp4"


def free_dir(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name} ({n})")
        n += 1
    return candidate
