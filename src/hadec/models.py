from dataclasses import dataclass, field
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
class Notice:
    """Aviso ou falha: o código permite traduzir, a mensagem é o texto em português."""

    code: str
    message: str
    params: dict = field(default_factory=dict)

    def __str__(self) -> str:
        return self.message


@dataclass(frozen=True)
class Kill:
    time: float
    killer: str
    target: str
    confirmed: bool
    frames: int
    score: float
    player: str = ""  # vazio só em análises antigas
