"""Percorre o vídeo e devolve as kills do jogador."""

from collections import Counter, deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace

import numpy as np

from .feed import FeedLine, group_lines, which_player
from .frames import changed, iter_crops, iter_keyframes
from .media import MediaError, keyframe_gap
from .models import Kill, Notice, Region, VideoInfo
from .names import SAME_TARGET, STRONG, similarity
from .tracker import Tracker

KEYFRAME_LIMIT = 3.0
REFINE_FPS = 4.0
SILENT_END = 5.0
NEARBY = 20.0


@dataclass(frozen=True)
class Options:
    names: list[str]
    region: Region
    start: float
    end: float
    fps: float
    tolerance: float
    ignored: list[str]
    players: list[list[str]] = field(default_factory=list)  # vazio: um jogador só, `names`

    def groups(self) -> list[list[str]]:
        """Os nomes de cada jogador procurado."""
        return self.players or [self.names]


@dataclass(frozen=True)
class Result:
    kills: list[Kill]
    completed: bool
    warnings: list[Notice]
    common_names: list[str]


def default_source(info: VideoInfo, options: Options) -> Iterator[tuple[float, np.ndarray]]:
    last = options.start
    if keyframe_gap(info, options.start, options.end) <= KEYFRAME_LIMIT:
        for last, image in iter_keyframes(info, options.region, options.start, options.end):
            yield last, image
        # depois do último quadro-chave ainda pode haver uma kill
        step = 1 / options.fps
        if last + step < options.end and options.end - last <= SILENT_END:
            for last, image in iter_crops(info, options.region, last + step, options.end,
                                          options.fps):
                yield last, image
    else:
        for last, image in iter_crops(info, options.region, options.start, options.end,
                                      options.fps):
            yield last, image
    if options.end - last > SILENT_END:
        raise MediaError("O vídeo terminou antes do esperado; o arquivo pode estar incompleto",
                         "truncated", name=info.path.name)


def _player_lines(lines: list[FeedLine], options: Options) -> list[tuple[str, str, float, str]]:
    """As linhas de kill de algum jogador procurado: matador, alvo, nota e jogador."""
    seen = []
    groups = options.groups()
    for line in lines:
        found = which_player(line, groups, options.tolerance, options.ignored)
        if found is not None:
            index, score = found
            if not any(c.isalpha() for c in line.target):
                score = min(score, STRONG - 1)  # alvo ilegível nunca é confirmado
            seen.append((line.killer, line.target, score, groups[index][0]))
    return seen


def _refine(info: VideoInfo, options: Options, reader, kill: Kill, before: float,
            others: list[str]) -> Kill:
    """Procura o instante em que a linha apareceu, entre a amostra anterior e a da kill.

    Uma linha só vale se parecer mais com esta vítima do que com as de kills próximas.
    """
    def is_this(target: str) -> bool:
        value = similarity(target, kill.target)
        return value >= SAME_TARGET and all(value > similarity(target, o) for o in others)

    crops = None
    try:
        crops = iter_crops(info, options.region, before, kill.time, REFINE_FPS)
        for time, image in crops:
            lines = _player_lines(group_lines(reader.read(image)), options)
            if any(is_this(target) for _, target, _, player in lines
                   if player == kill.player):
                return replace(kill, time=time)
    except Exception:  # sem o ajuste, vale o horário da amostra
        pass
    finally:
        close = getattr(crops, "close", None)
        if close:
            close()
    return kill


class _Cancelled(Exception):
    pass


def _read_frames(frames: Iterator, reader, cancelled: Callable[[], bool],
                 workers: int) -> Iterator[tuple[float, list[FeedLine]]]:
    """Lê vários quadros ao mesmo tempo e devolve as linhas na ordem do vídeo.

    Se o vídeo falhar ou o usuário cancelar, os quadros já recebidos saem antes do erro.
    """
    waiting: deque[tuple[float, Future]] = deque()
    previous = future = error = None
    pool = ThreadPoolExecutor(workers)
    try:
        frames = iter(frames)
        while True:
            try:
                item = next(frames, None)
                if item is None:
                    break
                if cancelled():
                    raise _Cancelled
                time, image = item
                if changed(previous, image):
                    future, previous = pool.submit(reader.read, image), image
            except Exception as e:
                error = e
                break
            waiting.append((time, future))
            while waiting and (len(waiting) >= 2 * workers or waiting[0][1].done()):
                t, f = waiting.popleft()
                yield t, group_lines(f.result())
        while waiting:
            t, f = waiting.popleft()
            yield t, group_lines(f.result())
        if error:
            raise error
    finally:
        pool.shutdown(cancel_futures=True)


def analyze(info: VideoInfo, options: Options, reader, progress: Callable[[float], None],
            cancelled: Callable[[], bool], source=None, refine: bool = True) -> Result:
    tracker = Tracker()
    killers: Counter[str] = Counter()
    warnings: list[Notice] = []
    times: list[float] = []
    completed = True
    workers = getattr(reader, "workers", 1)
    length = max(options.end - options.start, 0.001)
    frames = (source or default_source)(info, options)
    try:
        for time, lines in _read_frames(frames, reader, cancelled, workers):
            killers.update({line.killer for line in lines})
            tracker.add(time, _player_lines(lines, options))
            times.append(time)
            progress(min(1.0, max(0.0, (time - options.start) / length)))
    except _Cancelled:
        completed = False
    except MediaError as e:
        completed = False
        warnings.append(e.notice())
    except Exception as e:  # o que já foi achado não pode se perder
        completed = False
        warnings.append(Notice("internal", f"Erro inesperado: {e}", {"detail": str(e)}))
    finally:
        close = getattr(frames, "close", None)
        if close:
            close()

    kills = tracker.kills()
    if refine:
        def refined(kill: Kill) -> Kill:
            before = max((t for t in times if t < kill.time), default=None)
            if before is None or cancelled():
                return kill
            others = [k.target for k in kills if k is not kill and k.player == kill.player
                      and abs(k.time - kill.time) <= NEARBY]
            return _refine(info, options, reader, kill, before, others)

        with ThreadPoolExecutor(workers) as pool:
            kills = sorted(pool.map(refined, kills), key=lambda k: k.time)
    warning = getattr(reader, "warning", None)
    if warning:
        warnings.append(warning)
    if completed:
        progress(1.0)
    common = [] if kills else [name for name, _ in killers.most_common(5)]
    return Result(kills, completed, warnings, common)
