"""Exporta os cortes copiando vídeo e áudio, sem recodificar."""

import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .cuts import Cut, clip_name, free_path, joined_name, merge_cuts
from .media import NO_WINDOW, MediaError, find_tool, keyframe_at_or_before, probe
from .models import VideoInfo

_TAIL = 0.05


@dataclass
class ExportReport:
    files: list[Path] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def real_start(info: VideoInfo, cut: Cut) -> float:
    return keyframe_at_or_before(info.path, cut.start)


def _run(args: list[str]) -> None:
    cmd = [str(find_tool("ffmpeg")), "-v", "error", "-nostdin", "-y", *args]
    r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode:
        raise MediaError(r.stderr.decode("utf-8", "replace").strip()[-300:] or "falha no FFmpeg")


def _copy(info: VideoInfo, start: float, end: float, out: Path) -> None:
    """Copia de um quadro-chave até o fim pedido."""
    # a folga evita que o arredondamento caia no quadro-chave anterior
    _run(["-ss", f"{start + 0.01:.6f}", "-i", str(info.path), "-t", f"{end - start + _TAIL:.6f}",
          "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
          "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", str(out)])


def _join(parts: list[Path], folder: Path, out: Path) -> None:
    listing = folder / "partes.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    _run(["-f", "concat", "-safe", "0", "-i", str(listing), "-map", "0", "-c", "copy",
          "-movflags", "+faststart", str(out)])


def _check(info: VideoInfo, out: Path, minimum: float) -> None:
    got = probe(out)
    same = (got.vcodec, got.width, got.height) == (info.vcodec, info.width, info.height)
    if not same or abs(got.fps - info.fps) > info.fps * 0.05:
        raise MediaError("o arquivo gerado não manteve o formato original")
    if bool(got.acodec) != bool(info.acodec):
        raise MediaError("o arquivo gerado perdeu o áudio")
    if got.duration < minimum - 0.15:
        raise MediaError("o arquivo gerado ficou menor que o trecho pedido")


def _needed_bytes(info: VideoInfo, cuts: list[Cut], clips: bool, joined: bool) -> float:
    rate = info.path.stat().st_size / max(info.duration, 0.001)
    # o vídeo único precisa das partes e do resultado ao mesmo tempo
    return rate * sum(c.end - c.start + 3 for c in cuts) * (int(clips) + 2 * int(joined)) * 1.1


def export(info: VideoInfo, cuts: list[Cut], player: str, folder: Path, clips: bool, joined: bool,
           progress: Callable[[float], None], cancelled: Callable[[], bool]) -> ExportReport:
    folder = Path(folder)
    if not folder.is_dir():
        raise MediaError(f"A pasta de saída não existe: {folder}")
    if shutil.disk_usage(folder)[2] < _needed_bytes(info, cuts, clips, joined):
        raise MediaError("Espaço em disco insuficiente na pasta de saída")

    report = ExportReport()
    if abs(info.width / info.height - 16 / 9) > 0.02:
        report.warnings.append(
            f"O vídeo é {info.width}x{info.height}, não 16:9; a proporção original foi mantida")

    total = max(1, (len(cuts) if clips else 0) + (1 if joined else 0))
    done = 0
    try:
        with tempfile.TemporaryDirectory(prefix=".hadec-", dir=folder) as name:
            temp = Path(name)
            if clips:
                for i, cut in enumerate(cuts, 1):
                    if cancelled():
                        return report
                    title = clip_name(player, i, cut)
                    try:
                        start = real_start(info, cut)
                        part = temp / "corte.mp4"
                        _copy(info, start, cut.end, part)
                        _check(info, part, cut.end - start)
                        target = free_path(folder / title)
                        part.rename(target)
                        report.files.append(target)
                    except (MediaError, OSError) as e:
                        report.failures.append((title, str(e)))
                    done += 1
                    progress(done / total)
            if joined and cuts and not cancelled():
                title = joined_name(player)
                try:
                    target = _export_joined(info, cuts, temp, folder / title, cancelled)
                    if target:
                        report.files.append(target)
                except (MediaError, OSError) as e:
                    report.failures.append((title, str(e)))
                progress(1.0)
    except PermissionError as e:
        raise MediaError(f"Sem permissão para gravar em {folder}") from e
    return report


def _export_joined(info: VideoInfo, cuts: list[Cut], temp: Path, wanted: Path,
                   cancelled: Callable[[], bool]) -> Path | None:
    # o quadro-chave pode recuar o início e fazer dois cortes se encontrarem
    spans = merge_cuts([Cut(real_start(info, c), c.end, c.kills) for c in cuts])
    parts = []
    for i, span in enumerate(spans):
        if cancelled():
            return None
        part = temp / f"parte{i:04}.mp4"
        _copy(info, span.start, span.end, part)
        _check(info, part, span.end - span.start)
        parts.append(part)
    out = temp / "todas.mp4"
    _join(parts, temp, out)
    _check(info, out, sum(s.end - s.start for s in spans))
    target = free_path(wanted)
    out.rename(target)
    return target
