"""Exporta os cortes copiando vídeo e áudio, sem recodificar."""

import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .cuts import (DEFAULT_PATTERN, Cut, clip_name, free_dir, free_path, joined_name, match_folder,
                   merge_cuts, player_folder, whole_name)
from .matches import Match
from .media import NO_WINDOW, MediaError, find_tool, keyframe_at_or_before, probe
from .models import Notice, VideoInfo

_TAIL = 0.05


@dataclass
class ExportReport:
    files: list[Path] = field(default_factory=list)
    failures: list[tuple[str, Notice]] = field(default_factory=list)
    warnings: list[Notice] = field(default_factory=list)
    matches: int = 0  # pastas de partida criadas


def real_start(info: VideoInfo, cut: Cut) -> float:
    return keyframe_at_or_before(info.path, cut.start)


def _run(args: list[str]) -> None:
    cmd = [str(find_tool("ffmpeg")), "-v", "error", "-nostdin", "-y", *args]
    r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode:
        raise MediaError(r.stderr.decode("utf-8", "replace").strip()[-300:] or "falha no FFmpeg",
                         "output_mismatch")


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
    if not same:
        raise MediaError("o arquivo gerado não manteve o formato original", "output_mismatch")
    if bool(got.acodec) != bool(info.acodec):
        raise MediaError("o arquivo gerado perdeu o áudio", "output_mismatch")
    if got.duration < minimum - 0.15:
        raise MediaError("o arquivo gerado ficou menor que o trecho pedido", "output_mismatch")


def _needed_bytes(info: VideoInfo, cuts: list[Cut], clips: bool, joined: bool) -> float:
    rate = info.path.stat().st_size / max(info.duration, 0.001)
    # o vídeo único precisa das partes e do resultado ao mesmo tempo
    return rate * sum(c.end - c.start + 3 for c in cuts) * (int(clips) + 2 * int(joined)) * 1.1


def export(info: VideoInfo, cuts: list[Cut], player: str, folder: Path, clips: bool, joined: bool,
           progress: Callable[[float], None], cancelled: Callable[[], bool],
           pattern: str = DEFAULT_PATTERN) -> ExportReport:
    folder = Path(folder)
    if not folder.is_dir():
        raise MediaError(f"A pasta de saída não existe: {folder}", "no_folder", folder=str(folder))
    if shutil.disk_usage(folder)[2] < _needed_bytes(info, cuts, clips, joined):
        raise MediaError("Espaço em disco insuficiente na pasta de saída", "disk_space")

    report = ExportReport()
    if abs(info.width / info.height - 16 / 9) > 0.02:
        size = f"{info.width}x{info.height}"
        report.warnings.append(Notice(
            "not_16_9", f"O vídeo é {size}, não 16:9; a proporção original foi mantida",
            {"size": size}))

    total = max(1, (len(cuts) if clips else 0) + (1 if joined else 0))
    done = 0
    try:
        with tempfile.TemporaryDirectory(prefix=".hadec-", dir=folder,
                                         ignore_cleanup_errors=True) as name:
            temp = Path(name)
            if clips:
                for i, cut in enumerate(cuts, 1):
                    if cancelled():
                        return report
                    title = clip_name(player, i, cut, pattern)
                    try:
                        start = real_start(info, cut)
                        part = temp / "corte.mp4"
                        _copy(info, start, cut.end, part)
                        _check(info, part, cut.end - start)
                        target = free_path(folder / title)
                        part.rename(target)
                        report.files.append(target)
                    except (MediaError, OSError) as e:
                        report.failures.append((title, _notice(e)))
                    done += 1
                    progress(done / total)
            if joined and cuts and not cancelled():
                title = joined_name(player)
                try:
                    target = _export_joined(
                        info, cuts, temp, folder / title, cancelled, report,
                        lambda p: progress((done + p) / total))
                    if target:
                        report.files.append(target)
                except (MediaError, OSError) as e:
                    report.failures.append((title, _notice(e)))
                if not cancelled():
                    progress(1.0)
    except PermissionError as e:
        raise MediaError(f"Sem permissão para gravar em {folder}", "no_permission",
                         folder=str(folder)) from e
    return report


def export_players(info: VideoInfo, by_player: dict[str, list[Cut]], folder: Path, clips: bool,
                   joined: bool, progress: Callable[[float], None], cancelled: Callable[[], bool],
                   pattern: str = DEFAULT_PATTERN) -> ExportReport:
    """Campeonato: os cortes de cada jogador vão para uma pasta com o nome dele."""
    folder = Path(folder)
    if not folder.is_dir():
        raise MediaError(f"A pasta de saída não existe: {folder}", "no_folder", folder=str(folder))
    players = [(p, cuts) for p, cuts in by_player.items() if cuts]
    every = [c for _, cuts in players for c in cuts]
    if shutil.disk_usage(folder)[2] < _needed_bytes(info, every, clips, joined):
        raise MediaError("Espaço em disco insuficiente na pasta de saída", "disk_space")
    report, share = ExportReport(), 1 / max(1, len(players))
    for n, (player, cuts) in enumerate(players):
        if cancelled():
            return report
        target = folder / player_folder(player)
        try:
            target.mkdir(exist_ok=True)
        except OSError as e:
            report.failures.append((target.name, _notice(e)))
            continue
        got = export(info, cuts, player, target, clips, joined,
                     lambda p, n=n: progress((n + p) * share), cancelled, pattern)
        _absorb(report, got)
        progress((n + 1) * share)
    if not players:
        progress(1.0)
    return report


def _absorb(report: ExportReport, got: ExportReport) -> None:
    report.files += got.files
    report.failures += got.failures
    report.warnings += [w for w in got.warnings if w not in report.warnings]


def _notice(e: Exception) -> Notice:
    return e.notice() if isinstance(e, MediaError) else Notice("internal", str(e), {"detail": str(e)})


def _export_joined(info: VideoInfo, cuts: list[Cut], temp: Path, wanted: Path,
                   cancelled: Callable[[], bool], report: ExportReport,
                   progress: Callable[[float], None]) -> Path | None:
    # o quadro-chave pode recuar o início e fazer dois cortes se encontrarem
    spans = merge_cuts([Cut(real_start(info, c), c.end, c.kills) for c in cuts])
    parts, seconds = [], 0.0
    for i, span in enumerate(spans):
        if cancelled():
            return None
        part = temp / f"parte{i:04}.mp4"
        try:
            _copy(info, span.start, span.end, part)
            _check(info, part, span.end - span.start)
        except (MediaError, OSError) as e:
            report.failures.append((f"{wanted.name} #{i + 1}", _notice(e)))
            continue
        parts.append(part)
        seconds += span.end - span.start
        progress((i + 1) / (len(spans) + 1))
    if not parts or cancelled():
        return None
    out = temp / "todas.mp4"
    _join(parts, temp, out)
    _check(info, out, seconds)
    target = free_path(wanted)
    out.rename(target)
    return target


@dataclass(frozen=True)
class MatchJob:
    match: Match
    cuts: list[Cut]
    players: dict[str, list[Cut]] | None = None  # Campeonato: cortes por jogador


def export_matches(info: VideoInfo, jobs: list[MatchJob], player: str, folder: Path, clips: bool,
                   joined: bool, whole: bool, margin: tuple[float, float],
                   progress: Callable[[float], None], cancelled: Callable[[], bool],
                   pattern: str = DEFAULT_PATTERN, day: date | None = None,
                   language: str = "pt") -> ExportReport:
    """Exporta cada partida em uma subpasta própria, com a partida inteira se pedida."""
    folder, day = Path(folder), day or date.today()
    if not folder.is_dir():
        raise MediaError(f"A pasta de saída não existe: {folder}", "no_folder", folder=str(folder))
    spans = [_whole_span(info, j.match, margin) for j in jobs]
    needed = sum(_needed_bytes(info, _job_cuts(j), clips, joined) for j in jobs)
    if whole:
        rate = info.path.stat().st_size / max(info.duration, 0.001)
        needed += rate * sum(e - s + 3 for s, e in spans) * 1.1
    if shutil.disk_usage(folder)[2] < needed:
        raise MediaError("Espaço em disco insuficiente na pasta de saída", "disk_space")

    report, share = ExportReport(), 1 / max(1, len(jobs))
    for n, (job, (start, end)) in enumerate(zip(jobs, spans)):
        if cancelled():
            return report
        number = job.match.number
        try:
            target = free_dir(folder / match_folder(number, day, language))
            target.mkdir()
        except OSError as e:
            report.failures.append((match_folder(number, day, language), _notice(e)))
            continue
        report.matches += 1
        units = (1 if clips or joined else 0) + (1 if whole else 0)
        part = share / max(1, units)
        if clips or joined:
            step = (lambda p, n=n: progress(n * share + p * part))
            if job.players is not None:
                got = export_players(info, job.players, target, clips, joined, step, cancelled,
                                     pattern)
            else:
                got = export(info, job.cuts, player, target, clips, joined, step, cancelled,
                             pattern)
            _absorb(report, got)
        if whole and not cancelled():
            title = whole_name(number, language)
            try:
                report.files.append(_export_whole(info, start, end, target / title))
            except (MediaError, OSError) as e:
                report.failures.append((title, _notice(e)))
        progress((n + 1) * share)
    if not jobs:
        progress(1.0)
    return report


def _job_cuts(job: MatchJob) -> list[Cut]:
    if job.players is None:
        return job.cuts
    return [c for cuts in job.players.values() for c in cuts]


def _whole_span(info: VideoInfo, match: Match, margin: tuple[float, float]) -> tuple[float, float]:
    end = min(info.duration, match.end + margin[1])
    return real_start(info, Cut(max(0.0, match.start - margin[0]), end, ())), end


def _export_whole(info: VideoInfo, start: float, end: float, wanted: Path) -> Path:
    with tempfile.TemporaryDirectory(prefix=".hadec-", dir=wanted.parent,
                                     ignore_cleanup_errors=True) as name:
        part = Path(name) / "partida.mp4"
        _copy(info, start, end, part)
        _check(info, part, end - start)
        target = free_path(wanted)
        part.rename(target)
        return target
