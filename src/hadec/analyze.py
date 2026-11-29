"""Percorre o vídeo e devolve as kills do jogador."""

from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from .feed import FeedLine, group_lines, player_kill
from .frames import changed, gpu_works, iter_crops, iter_keyframes
from .media import MediaError, keyframe_gap
from .models import Kill, Region, VideoInfo
from .names import SAME_TARGET, similarity
from .tracker import Tracker

KEYFRAME_LIMIT = 3.0
REFINE_FPS = 4.0


@dataclass(frozen=True)
class Options:
    names: list[str]
    region: Region
    start: float
    end: float
    fps: float
    tolerance: float
    ignored: list[str]
    decode: Literal["auto", "gpu", "cpu"]


@dataclass(frozen=True)
class Result:
    kills: list[Kill]
    completed: bool
    warnings: list[str]
    common_names: list[str]


def default_source(info: VideoInfo, options: Options,
                   gpu: bool) -> Iterator[tuple[float, np.ndarray]]:
    if keyframe_gap(info, options.start, options.end) <= KEYFRAME_LIMIT:
        return iter_keyframes(info, options.region, options.start, options.end, gpu)
    return iter_crops(info, options.region, options.start, options.end, options.fps, gpu)


def _player_lines(lines: list[FeedLine], options: Options) -> list[tuple[str, str, float]]:
    seen = []
    for line in lines:
        score = player_kill(line, options.names, options.tolerance, options.ignored)
        if score is not None:
            seen.append((line.killer, line.target, score))
    return seen


def _refine(info: VideoInfo, options: Options, reader, kill: Kill, before: float,
            gpu: bool) -> Kill:
    """Procura o instante em que a linha apareceu, entre a amostra anterior e a da kill."""
    crops = None
    try:
        crops = iter_crops(info, options.region, before, kill.time, REFINE_FPS, gpu)
        for time, image in crops:
            lines = _player_lines(group_lines(reader.read(image)), options)
            if any(similarity(target, kill.target) >= SAME_TARGET for _, target, _ in lines):
                return replace(kill, time=time)
    except MediaError:
        pass
    finally:
        close = getattr(crops, "close", None)
        if close:
            close()
    return kill


def analyze(info: VideoInfo, options: Options, reader, progress: Callable[[float], None],
            cancelled: Callable[[], bool], source=None, refine: bool = True) -> Result:
    gpu = options.decode == "gpu"
    if gpu and not gpu_works(info):
        raise MediaError("A GPU não conseguiu decodificar este vídeo")

    tracker = Tracker()
    killers: Counter[str] = Counter()
    warnings: list[str] = []
    times: list[float] = []
    completed = True
    previous = None
    lines: list[FeedLine] = []
    length = max(options.end - options.start, 0.001)
    frames = (source or default_source)(info, options, gpu)
    try:
        for time, image in frames:
            if cancelled():
                completed = False
                break
            if changed(previous, image):
                lines, previous = group_lines(reader.read(image)), image
            killers.update({line.killer for line in lines})
            tracker.add(time, _player_lines(lines, options))
            times.append(time)
            progress(min(1.0, max(0.0, (time - options.start) / length)))
    except MediaError as e:
        completed = False
        warnings.append(str(e))
    finally:
        close = getattr(frames, "close", None)
        if close:
            close()

    kills = tracker.kills()
    if refine:
        refined = []
        for kill in kills:
            before = max((t for t in times if t < kill.time), default=None)
            if before is None or cancelled():
                refined.append(kill)
            else:
                refined.append(_refine(info, options, reader, kill, before, gpu))
        kills = sorted(refined, key=lambda k: k.time)
    if completed:
        progress(1.0)
    common = [] if kills else [name for name, _ in killers.most_common(5)]
    return Result(kills, completed, warnings, common)
