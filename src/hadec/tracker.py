"""Junta as aparições da mesma linha em uma única kill."""

from collections import Counter
from dataclasses import dataclass, field

from .models import Kill
from .names import SAME_TARGET, STRONG, similarity

WINDOW = 10.0
# a linha dura uns 9 s; depois de sumir, só volta a ser a mesma dentro deste prazo
LINE_LIFE = 12.0


@dataclass
class _Track:
    killer: str
    first: float
    last: float
    score: float
    targets: Counter = field(default_factory=Counter)
    player: str = ""

    @property
    def target(self) -> str:
        return self.targets.most_common(1)[0][0]


class Tracker:
    def __init__(self) -> None:
        self._tracks: list[_Track] = []
        self._previous = float("-inf")

    def add(self, time: float, seen: list[tuple]) -> None:
        """`seen`: (matador, alvo, nota) ou (matador, alvo, nota, jogador)."""
        seen = [(*s, "")[:4] for s in seen]
        pairs = sorted(
            ((similarity(target, t.target), i, j)
             for i, (_, target, _, player) in enumerate(seen)
             for j, t in enumerate(self._tracks)
             if time - t.last <= WINDOW and t.player == player),
            key=lambda p: -p[0],
        )
        lines: set[int] = set()
        tracks: set[int] = set()
        for value, i, j in pairs:
            if i in lines or j in tracks or not self._same(self._tracks[j], value, time):
                continue
            lines.add(i)
            tracks.add(j)
            track = self._tracks[j]
            track.last = time
            track.score = max(track.score, seen[i][2])
            track.targets[seen[i][1]] += 1
        for i, (killer, target, score, player) in enumerate(seen):
            if i not in lines:
                self._tracks.append(_Track(killer, time, time, score, Counter({target: 1}),
                                           player))
        self._previous = time

    def _same(self, track: _Track, value: float, time: float) -> bool:
        if track.last >= self._previous:
            return value >= SAME_TARGET
        return value >= STRONG and time - track.first <= LINE_LIFE

    def kills(self) -> list[Kill]:
        result = []
        for t in self._tracks:
            frames = t.targets.total()
            result.append(Kill(t.first, t.killer, t.target, frames >= 2 and t.score >= STRONG,
                               frames, t.score, t.player))
        return sorted(result, key=lambda k: k.time)
