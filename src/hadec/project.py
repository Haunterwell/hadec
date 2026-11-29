"""Salva e reabre o resultado de uma análise."""

import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from .analyze import Options, Result
from .media import MediaError
from .models import Kill, Region, VideoInfo

VERSION = 1


def check_target(path: Path, video: Path) -> None:
    """Recusa destinos que destruiriam um arquivo ou onde não dá para gravar."""
    path = Path(path)
    if path.resolve() == Path(video).resolve():
        raise MediaError("A análise não pode ser salva por cima do vídeo")
    if path.exists():
        load_project(path)  # só substitui uma análise anterior
    try:
        with tempfile.TemporaryFile(dir=path.parent):
            pass
    except OSError as e:
        raise MediaError(f"Não é possível gravar em {path.parent}") from e


def save_project(path: Path, info: VideoInfo, options: Options, result: Result) -> None:
    check_target(path, info.path)
    data = {
        "version": VERSION,
        "video": asdict(info) | {"path": str(info.path)},
        "options": asdict(options),
        "result": asdict(result),
    }
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def load_project(path: Path) -> tuple[VideoInfo, Options, Result]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["version"] != VERSION:
            raise ValueError("versão desconhecida")
        video = VideoInfo(**(data["video"] | {"path": Path(data["video"]["path"])}))
        options = Options(**(data["options"] | {"region": Region(**data["options"]["region"])}))
        kills = [Kill(**k) for k in data["result"]["kills"]]
        return video, options, Result(**(data["result"] | {"kills": kills}))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise MediaError(f"{Path(path).name} não é uma análise válida") from e
