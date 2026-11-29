from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Region:
    """Área da imagem em proporções de 0 a 1."""

    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class VideoInfo:
    path: Path
    duration: float
    width: int
    height: int
    fps: float
    vcodec: str
    acodec: str | None


@dataclass(frozen=True)
class TextBox:
    text: str
    x: float
    y: float
    w: float
    h: float
    score: float


@dataclass(frozen=True)
class Kill:
    time: float
    killer: str
    target: str
    confirmed: bool
    frames: int
    score: float
