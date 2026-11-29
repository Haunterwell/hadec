"""Junta as aparições da mesma linha em uma única kill."""

from collections import Counter
from dataclasses import dataclass, field

from .models import Kill
from .names import SAME_TARGET, STRONG, similarity

WINDOW = 10.0


@dataclass
class _Track:
    killer: str
    first: float
    last: float
    score: float
    targets: Counter = field(default_factory=Counter)

    @property
    def target(self) -> str:
        return self.targets.most_common(1)[0][0]


class Tracker:
    def __init__(self) -> None:
        self._tracks: list[_Track] = []

    def add(self, time: float, seen: list[tuple[str, str, float]]) -> None:
        pairs = sorted(
            ((similarity(target, t.target), i, j)
             for i, (_, target, _) in enumerate(seen)
             for j, t in enumerate(self._tracks) if time - t.last <= WINDOW),
            key=lambda p: -p[0],
        )
        lines: set[int] = set()
        tracks: set[int] = set()
        for value, i, j in pairs:
            if value < SAME_TARGET or i in lines or j in tracks:
                continue
            lines.add(i)
            tracks.add(j)
            track = self._tracks[j]
            track.last = time
            track.score = max(track.score, seen[i][2])
            track.targets[seen[i][1]] += 1
        for i, (killer, target, score) in enumerate(seen):
            if i not in lines:
                self._tracks.append(_Track(killer, time, time, score, Counter({target: 1})))

    def kills(self) -> list[Kill]:
        result = []
        for t in self._tracks:
            frames = t.targets.total()
            result.append(Kill(t.first, t.killer, t.target, frames >= 2 and t.score >= STRONG,
                               frames, t.score))
        return sorted(result, key=lambda k: k.time)
