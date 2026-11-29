"""Localiza o FFmpeg e lê informações do vídeo."""

import json
import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from .models import Notice, VideoInfo

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_VENDOR = Path(__file__).parents[2] / "vendor" / "ffmpeg" / "bin"


class MediaError(Exception):
    def __init__(self, message: str, code: str = "error", **params):
        super().__init__(message)
        self.code = code
        self.params = params

    def notice(self) -> Notice:
        return Notice(self.code, str(self), self.params)


def find_tool(name: str) -> Path:
    exe = f"{name}.exe" if os.name == "nt" else name
    folders = [Path(d) for d in [os.environ.get("HADEC_FFMPEG_DIR")] if d] + [_VENDOR]
    for folder in folders:
        if (folder / exe).is_file():
            return folder / exe
    found = shutil.which(name)
    if not found:
        raise MediaError(f"{name} não foi encontrado", "tool_missing", name=name)
    return Path(found)


def ffprobe_json(path: Path, *args: str) -> dict:
    cmd = [str(find_tool("ffprobe")), "-v", "error", "-of", "json", *args, str(path)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=NO_WINDOW)
    if r.returncode:
        raise MediaError(f"Não foi possível ler {path.name}: {r.stderr.strip()[-300:]}",
                         "unreadable", name=path.name)
    return json.loads(r.stdout)


def probe(path: Path) -> VideoInfo:
    path = Path(path).absolute()
    data = ffprobe_json(path, "-show_streams", "-show_format")
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    try:
        return VideoInfo(
            path, float(data["format"]["duration"]), video["width"], video["height"],
            float(Fraction(video["avg_frame_rate"])), video["codec_name"],
            audio["codec_name"] if audio else None,
        )
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
        raise MediaError(f"{path.name} não é um vídeo válido", "not_video", name=path.name) from e


def keyframe_at_or_before(path: Path, time: float) -> float:
    path = Path(path)
    origin = float(ffprobe_json(path, "-show_format")["format"].get("start_time", 0))
    window = 30.0
    while True:
        begin = max(0.0, time - window)
        data = ffprobe_json(
            path, "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
            "-read_intervals", f"{begin + origin:.6f}%{time + origin + 0.1:.6f}",
        )
        keys = [float(p["pts_time"]) - origin for p in data.get("packets", [])
                if "K" in p.get("flags", "") and "pts_time" in p]
        keys = [k for k in keys if k <= time + 0.001]
        if keys:
            return max(0.0, max(keys))
        if begin == 0:
            return 0.0
        window *= 2


def keyframe_gap(info: VideoInfo, start: float, end: float) -> float:
    """Maior intervalo entre quadros-chave em até três amostras de 30 s do trecho."""
    origin = float(ffprobe_json(info.path, "-show_format")["format"].get("start_time", 0))
    span = max(0.0, end - start - 30)
    worst = 0.0
    for begin in {start, start + span / 2, start + span}:
        data = ffprobe_json(
            info.path, "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
            "-read_intervals", f"{begin + origin:.6f}%{min(begin + 30, end) + origin:.6f}",
        )
        keys = sorted(float(p["pts_time"]) for p in data.get("packets", [])
                      if "K" in p.get("flags", "") and "pts_time" in p)
        gaps = [b - a for a, b in zip(keys, keys[1:])]
        worst = max(worst, max(gaps, default=float("inf")))
    return worst
