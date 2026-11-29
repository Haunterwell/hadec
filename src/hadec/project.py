"""Salva e reabre o resultado de uma análise."""

import json
from dataclasses import asdict
from pathlib import Path

from .analyze import Options, Result
from .media import MediaError
from .models import Kill, Region, VideoInfo

VERSION = 1


def save_project(path: Path, info: VideoInfo, options: Options, result: Result) -> None:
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
