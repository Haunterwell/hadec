"""Salva e reabre o resultado de uma análise."""

import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from .analyze import Options, Result
from .checks import BAD, boolean, number, optional, region, text, texts, whole
from .media import MediaError
from .models import Kill, Notice, VideoInfo

VERSION = 2


def check_target(path: Path, video: Path) -> None:
    """Recusa destinos que destruiriam um arquivo ou onde não dá para gravar."""
    path = Path(path)
    if path.resolve() == Path(video).resolve():
        raise MediaError("A análise não pode ser salva por cima do vídeo", "project_target")
    if path.exists():
        load_project(path)  # só substitui uma análise anterior
    try:
        with tempfile.TemporaryFile(dir=path.parent):
            pass
    except OSError as e:
        raise MediaError(f"Não é possível gravar em {path.parent}", "no_permission",
                         folder=str(path.parent)) from e


def dump(info: VideoInfo, options: Options, result: Result) -> dict:
    return {
        "version": VERSION,
        "video": asdict(info) | {"path": str(info.path)},
        "options": asdict(options),
        "result": asdict(result),
    }


def save_project(path: Path, info: VideoInfo, options: Options, result: Result) -> None:
    check_target(path, info.path)
    data = dump(info, options, result)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def parse(data: dict) -> tuple[VideoInfo, Options, Result]:
    """Confere cada valor: um arquivo estragado ou editado à mão não pode chegar às telas."""
    if data["version"] not in (1, VERSION):
        raise ValueError("versão desconhecida")
    v = data["video"]
    video = VideoInfo(Path(text(v["path"])), number(0.001, 1e6)(v["duration"]), whole(2)(v["width"]),
                      whole(2)(v["height"]), number(0, 1e4)(v["fps"]), text(v["vcodec"]),
                      optional(text)(v["acodec"]))
    o = data["options"]
    names = texts(o["names"])
    start, end = number(0, 1e6)(o["start"]), number(0, 1e6)(o["end"])
    if not names or not all(n.strip() for n in names) or start >= end or start >= video.duration:
        raise ValueError
    players = [texts(p) for p in o.get("players", [])]
    if not all(p and all(n.strip() for n in p) for p in players):
        raise ValueError
    options = Options(names, region(o["region"]), start, end, number(0.001, 60)(o["fps"]),
                      number(0, 100)(o["tolerance"]), texts(o["ignored"]), players)
    r = data["result"]
    result = Result([parse_kill(k, video) for k in r["kills"]], boolean(r["completed"]),
                    [_notice(w) for w in r["warnings"]], texts(r["common_names"]))
    return video, options, result


def parse_kill(k: dict, video: VideoInfo) -> Kill:
    return Kill(number(0, video.duration + 1)(k["time"]), text(k["killer"]), text(k["target"]),
                boolean(k["confirmed"]), whole(0)(k["frames"]), number(0, 100.001)(k["score"]),
                text(k.get("player", "")))


def _notice(w) -> Notice:
    if isinstance(w, str):
        return Notice("internal", w, {"detail": w})
    if not isinstance(w["params"], dict):
        raise ValueError
    return Notice(text(w["code"]), text(w["message"]), w["params"])


def load_project(path: Path) -> tuple[VideoInfo, Options, Result]:
    try:
        return parse(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, *BAD) as e:
        raise MediaError(f"{Path(path).name} não é uma análise válida", "bad_project",
                         name=Path(path).name) from e
