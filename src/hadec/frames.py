"""Entrega recortes do killfeed em fluxo, sem carregar o vídeo."""

import queue
import re
import subprocess
import threading
from collections import deque
from collections.abc import Iterator

import cv2
import numpy as np

from .media import NO_WINDOW, MediaError, find_tool
from .models import Region, VideoInfo

_GPU = ["-hwaccel", "d3d11va", "-hwaccel_output_format", "d3d11"]
_GPU_FILTER = "hwdownload,format=nv12,"
_PTS = re.compile(rb"pts_time:\s*(-?[\d.]+)")


def gpu_works(info: VideoInfo) -> bool:
    cmd = [str(find_tool("ffmpeg")), "-v", "error", *_GPU, "-i", str(info.path), "-t", "1",
           "-map", "0:v:0", "-vf", _GPU_FILTER + "null", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=30, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return False
    return r.returncode == 0


def _pixels(region: Region, info: VideoInfo) -> tuple[int, int, int, int]:
    x = min(max(0, round(region.x * info.width)), info.width - 2) // 2 * 2
    y = min(max(0, round(region.y * info.height)), info.height - 2) // 2 * 2
    w = max(2, min(round(region.w * info.width), info.width - x) // 2 * 2)
    h = max(2, min(round(region.h * info.height), info.height - y) // 2 * 2)
    return x, y, w, h


def _stream(cmd: list[str], w: int, h: int, name: str,
            on_line=None) -> Iterator[np.ndarray]:
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=NO_WINDOW)
    errors: deque[bytes] = deque(maxlen=20)
    damaged = threading.Event()

    def drain() -> None:
        for line in proc.stderr:
            if not (on_line and on_line(line)):
                errors.append(line)
                if b"[error]" in line or b"[fatal]" in line:
                    damaged.set()

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    size = w * h * 3
    try:
        while len(data := proc.stdout.read(size)) == size:
            yield np.frombuffer(data, np.uint8).reshape(h, w, 3)
        code = proc.wait()
        reader.join(timeout=5)
        if code:
            detail = b"".join(errors).decode("utf-8", "replace").strip()[-300:]
            raise MediaError(f"Falha ao decodificar {name}: {detail}", "decode_failed", name=name)
        if damaged.is_set():
            raise MediaError(f"Parte de {name} está corrompida e não pôde ser lida",
                             "damaged", name=name)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        reader.join(timeout=5)
        proc.stdout.close()
        proc.stderr.close()


def _command(info: VideoInfo, start: float, end: float, gpu: bool, level: str, pre: list[str],
             filters: str, post: list[str]) -> list[str]:
    return [str(find_tool("ffmpeg")), "-hide_banner", "-nostats", "-v", f"level+{level}", "-nostdin",
            *(_GPU if gpu else []), *pre, "-ss", f"{start:.6f}", "-i", str(info.path),
            "-t", f"{end - start:.6f}", "-map", "0:v:0",
            "-vf", (_GPU_FILTER if gpu else "") + filters, *post,
            "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]


def iter_crops(info: VideoInfo, region: Region, start: float, end: float,
               fps: float = 2.0, gpu: bool = False) -> Iterator[tuple[float, np.ndarray]]:
    x, y, w, h = _pixels(region, info)
    cmd = _command(info, start, end, gpu, "error", [],
                   f"fps={fps}:round=up,crop={w}:{h}:{x}:{y}", [])
    for n, image in enumerate(_stream(cmd, w, h, info.path.name)):
        # round=up entrega o quadro do horário exato; a sobra após o fim é descartada
        if start + n / fps < end - 1e-6:
            yield start + n / fps, image


def iter_keyframes(info: VideoInfo, region: Region, start: float, end: float,
                   gpu: bool = False) -> Iterator[tuple[float, np.ndarray]]:
    """Só os quadros-chave, com o horário real de cada um."""
    x, y, w, h = _pixels(region, info)
    times: queue.Queue[float] = queue.Queue()

    def on_line(line: bytes) -> bool:
        if b"showinfo" not in line:
            return False
        found = _PTS.search(line)
        if found:
            times.put(float(found[1]))
        return True

    cmd = _command(info, start, end, gpu, "info", ["-skip_frame", "nokey"],
                   f"crop={w}:{h}:{x}:{y},showinfo=checksum=0", ["-fps_mode", "passthrough"])
    for image in _stream(cmd, w, h, info.path.name, on_line):
        try:
            yield start + times.get(timeout=10), image
        except queue.Empty:
            raise MediaError(f"Sem horário de quadro em {info.path.name}", "decode_failed",
                             name=info.path.name) from None


def grab_frame(info: VideoInfo, time: float) -> np.ndarray:
    x, y, w, h = _pixels(Region(0, 0, 1, 1), info)
    cmd = _command(info, time, time + 1, False, "error", [], f"crop={w}:{h}:{x}:{y}",
                   ["-frames:v", "1"])
    frames = _stream(cmd, w, h, info.path.name)
    try:
        image = next(frames, None)
    finally:
        frames.close()
    if image is None:
        raise MediaError(f"Não há imagem nesse instante de {info.path.name}", "decode_failed",
                         name=info.path.name)
    return image


def changed(previous: np.ndarray | None, current: np.ndarray) -> bool:
    if previous is None or previous.shape != current.shape:
        return True
    diff = cv2.absdiff(previous, current).max(axis=2)
    return float((diff > 30).mean()) > 0.002


def cut_out(image: np.ndarray, region: Region, info: VideoInfo) -> np.ndarray:
    """O mesmo recorte que a análise usa, tirado de um quadro inteiro."""
    x, y, w, h = _pixels(region, info)
    return image[y:y + h, x:x + w].copy()
