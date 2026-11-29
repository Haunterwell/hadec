"""Entrega recortes do killfeed em fluxo, sem carregar o vídeo."""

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


def iter_crops(info: VideoInfo, region: Region, start: float, end: float,
               fps: float = 2.0, gpu: bool = False) -> Iterator[tuple[float, np.ndarray]]:
    x, y, w, h = _pixels(region, info)
    chain = (_GPU_FILTER if gpu else "") + f"fps={fps}:round=down,crop={w}:{h}:{x}:{y}"
    cmd = [str(find_tool("ffmpeg")), "-v", "error", "-nostdin", *(_GPU if gpu else []),
           "-ss", f"{start:.6f}", "-i", str(info.path), "-t", f"{end - start:.6f}",
           "-map", "0:v:0", "-vf", chain, "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=NO_WINDOW)
    errors: deque[bytes] = deque(maxlen=20)
    drain = threading.Thread(target=lambda: errors.extend(proc.stderr), daemon=True)
    drain.start()
    size = w * h * 3
    n = 0
    try:
        while True:
            data = proc.stdout.read(size)
            if len(data) < size:
                break
            yield start + n / fps, np.frombuffer(data, np.uint8).reshape(h, w, 3)
            n += 1
        code = proc.wait()
        drain.join(timeout=5)
        if code or n == 0:
            detail = b"".join(errors).decode("utf-8", "replace").strip()[-300:]
            raise MediaError(f"Falha ao decodificar {info.path.name}: {detail}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        drain.join(timeout=5)
        proc.stdout.close()
        proc.stderr.close()


def changed(previous: np.ndarray | None, current: np.ndarray) -> bool:
    if previous is None or previous.shape != current.shape:
        return True
    diff = cv2.absdiff(previous, current).max(axis=2)
    return float((diff > 30).mean()) > 0.002
