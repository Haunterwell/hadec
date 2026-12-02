"""Linha de comando do HADEC."""

import argparse
import signal
import sys
import threading
from pathlib import Path

from .analyze import Options, Result, analyze
from .cuts import Cut, plan_cuts, plan_player_cuts
from .export import MatchJob, export, export_matches, export_players
from .feed import DEFAULT_IGNORED, group_lines, player_kill
from .frames import iter_crops
from .i18n import players_summary, summary_text
from .matches import CLOCK, CODE, MatchArea, find_matches, video_look
from .media import MediaError, probe
from .models import Kill, Region
from .names import DEFAULT_TOLERANCE
from .project import check_target, load_project, save_project
from .session import parse_players, repeated_players


def summary(player: str, kills: list[Kill], clips: int, completed: bool) -> str:
    return summary_text(player, kills, clips, completed, "pt")


def _clock(t: float) -> str:
    return f"{int(t) // 3600:02}:{int(t) // 60 % 60:02}:{t % 60:04.1f}"


def _check_export(p: argparse.ArgumentParser, a: argparse.Namespace) -> None:
    if a.partidas and a.area_partida is None:
        p.error("--partidas precisa de --area-partida")
    if a.partida_inteira and not a.partidas:
        p.error("--partida-inteira precisa de --partidas")


def _check_analyze(p: argparse.ArgumentParser, a: argparse.Namespace) -> None:
    if not a.jogador:
        return
    if a.alias:
        p.error("--alias não vale com --jogador; ponha os outros nomes depois de vírgula")
    a.players = [g for text in a.jogador for g in parse_players(text)]
    if len(a.players) != len(a.jogador):
        p.error("--jogador precisa de pelo menos um nome")
    if repeated_players(a.players):
        p.error("há jogadores repetidos em --jogador")


def _region(text: str) -> Region:
    try:
        region = Region(*(float(v) for v in text.split(",")))
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("use x,y,largura,altura entre 0 e 1") from None
    if not (0 <= region.x < 1 and 0 <= region.y < 1 and 0 < region.w <= 1 and 0 < region.h <= 1):
        raise argparse.ArgumentTypeError("use x,y,largura,altura entre 0 e 1")
    return region


def _positive(text: str) -> float:
    value = float(text)
    if not 0 < value <= 60:
        raise argparse.ArgumentTypeError("use um valor maior que 0 e até 60")
    return value


def _no_kills(result: Result) -> None:
    print("Nenhuma kill encontrada. Confira o nickname e a área com test-frame.")
    if result.common_names:
        print("Nomes mais lidos: " + ", ".join(result.common_names))


def _choose(kills: list[Kill]) -> list[Kill]:
    sure = [k for k in kills if k.confirmed]
    mixed = 0 < len(sure) < len(kills)
    question = (f"Deseja cortar todas? [t] todas ({len(kills)})"
                + (f"  [c] só confirmadas ({len(sure)})" if mixed else "")
                + "  [e] escolher  [n] agora não: ")
    while True:
        try:
            reply = input(question).strip().casefold()
            if reply == "t":
                return kills
            if reply == "c" and mixed:
                return sure
            if reply == "n":
                return []
            if reply == "e":
                for i, k in enumerate(kills, 1):
                    doubt = "" if k.confirmed else "  (duvidosa)"
                    print(f"  {i}. {_clock(k.time)}  {k.killer} -> {k.target}{doubt}")
                numbers = {int(n) for n in input("Números, separados por vírgula: ").split(",")}
                if numbers and all(1 <= n <= len(kills) for n in numbers):
                    return [kills[n - 1] for n in sorted(numbers)]
        except ValueError:
            pass
        except EOFError:
            return []
        print("Resposta inválida.")


def _analyze(a: argparse.Namespace) -> int:
    from .ocr import Reader

    info = probe(a.video)
    check_target(a.project, a.video)
    players = a.players if a.jogador else []
    names = [g[0] for g in players] if players else [a.name, *a.alias]
    options = Options(names, a.region, a.start, min(a.end or info.duration, info.duration),
                      a.fps, a.tolerance, DEFAULT_IGNORED + a.ignore, players)
    if not 0 <= options.start < options.end:
        raise MediaError("O trecho a analisar é inválido")
    def progress(p: float) -> None:
        print(f"\r{p:6.1%}", end="", file=sys.stderr, flush=True)

    stop = threading.Event()
    handler = signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        result = analyze(info, options, Reader(device=a.ocr), progress, stop.is_set)
    finally:
        signal.signal(signal.SIGINT, handler)
    print(file=sys.stderr)
    save_project(a.project, info, options, result)
    for w in result.warnings:
        print(f"Aviso: {w}", file=sys.stderr)
    if not result.kills:
        _no_kills(result)
        return 0
    if players:
        clips = sum(len(c) for c in plan_player_cuts([(k, 8, 4) for k in result.kills],
                                                    info.duration).values())
    else:
        clips = len(plan_cuts([(k, 8, 4) for k in result.kills], info.duration, True))
    if players:
        print(players_summary(result.kills, clips, result.completed, "pt"))
    else:
        print(summary(a.name, result.kills, clips, result.completed))
    for k in result.kills:
        print(f"  {_clock(k.time)}  {k.killer} -> {k.target}{'' if k.confirmed else '  (duvidosa)'}")
    return 0


def _export(a: argparse.Namespace) -> int:
    info, options, result = load_project(a.project)
    if not a.out.is_dir():
        raise MediaError(f"A pasta de saída não existe: {a.out}", "no_folder", folder=str(a.out))
    player = options.names[0]
    if not result.kills:
        _no_kills(result)
        return 0

    def cuts_for(kills: list[Kill]) -> list[Cut]:
        return plan_cuts([(k, a.before, a.after) for k in kills], info.duration, not a.no_merge)

    def players_for(kills: list[Kill]) -> dict[str, list[Cut]] | None:
        if not options.players:
            return None
        return plan_player_cuts([(k, a.before, a.after) for k in kills], info.duration)

    every = players_for(result.kills)
    count = (sum(len(c) for c in every.values()) if every is not None
             else len(cuts_for(result.kills)))
    if options.players:
        print(players_summary(result.kills, count, result.completed, "pt"))
    else:
        print(summary(player, result.kills, count, result.completed))
    if a.yes == "all":
        kills = result.kills
    elif a.yes == "confirmed":
        kills = [k for k in result.kills if k.confirmed]
    else:
        kills = _choose(result.kills)
    if not kills:
        print("Nada foi cortado.")
        return 0
    clips, joined = a.mode in ("clips", "both"), a.mode in ("joined", "both")
    jobs = _match_jobs(a, info, kills, cuts_for, players_for) if a.partidas else []
    if jobs:
        report = export_matches(info, jobs, player, a.out, clips, joined, a.partida_inteira,
                                (a.before, a.after), lambda p: None, lambda: False)
    elif options.players:
        report = export_players(info, players_for(kills), a.out, clips, joined, lambda p: None,
                                lambda: False)
    else:
        report = export(info, cuts_for(kills), player, a.out, clips, joined, lambda p: None,
                        lambda: False)
    for w in report.warnings:
        print(f"Aviso: {w}", file=sys.stderr)
    for name, reason in report.failures:
        print(f"Falhou: {name}: {reason}", file=sys.stderr)
    for f in report.files:
        print(f)
    return 1 if report.failures else 0


def _match_reader():
    from .ocr import Reader

    return Reader()


def _match_jobs(a: argparse.Namespace, info, kills: list[Kill], cuts_for,
                players_for) -> list[MatchJob]:
    area = MatchArea(CLOCK if a.partidas == "relogio" else CODE, a.area_partida)
    look = video_look(info, area, _match_reader())
    matches = find_matches([k.time for k in kills], look, area.kind, info.duration)
    if not matches:
        print("Aviso: Não achei o relógio; os clipes ficaram direto na pasta.", file=sys.stderr)
    jobs = []
    for m in matches:
        members = [kills[i] for i in m.members]
        jobs.append(MatchJob(m, cuts_for(members), players_for(members)))
    return jobs


def _test_frame(a: argparse.Namespace) -> int:
    from .ocr import Reader

    info = probe(a.video)
    image = next(iter(iter_crops(info, a.region, a.at, min(a.at + 1, info.duration), 2.0)), None)
    if image is None:
        raise MediaError("Não há imagem nesse instante")
    boxes = Reader().read(image[1])
    print("Textos: " + " | ".join(b.text for b in boxes))
    for line in group_lines(boxes):
        score = player_kill(line, [a.name], a.tolerance, DEFAULT_IGNORED)
        kind = "ignorada" if score is None else f"kill ({score:.0f})"
        print(f"{line.killer} -> {line.target}: {kind}")
    return 0


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hadec", description="HADEC - Deadlock vod cut")
    sub = p.add_subparsers(required=True)

    def common(q: argparse.ArgumentParser, player: bool = True) -> None:
        q.add_argument("video", type=Path)
        if player:
            q.add_argument("--name", required=True)
        q.add_argument("--region", type=_region, required=True)
        q.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)

    q = sub.add_parser("test-frame")
    common(q)
    q.add_argument("--at", type=float, required=True)
    q.set_defaults(run=_test_frame)

    q = sub.add_parser("analyze")
    common(q, player=False)
    who = q.add_mutually_exclusive_group(required=True)
    who.add_argument("--name")
    who.add_argument("--jogador", action="append", metavar="NOME[,OUTRO]",
                     help="Campeonato: um jogador por opção, repetível")
    q.add_argument("--project", type=Path, required=True)
    q.add_argument("--alias", action="append", default=[])
    q.add_argument("--ignore", action="append", default=[])
    q.add_argument("--start", type=float, default=0.0)
    q.add_argument("--end", type=float)
    q.add_argument("--fps", type=_positive, default=2.0)
    q.add_argument("--ocr", choices=["cpu", "gpu"], default="cpu")
    q.set_defaults(run=_analyze, check=_check_analyze)

    q = sub.add_parser("export")
    q.add_argument("project", type=Path)
    q.add_argument("--out", type=Path, required=True)
    q.add_argument("--before", type=float, default=8.0)
    q.add_argument("--after", type=float, default=4.0)
    q.add_argument("--no-merge", action="store_true")
    q.add_argument("--mode", choices=["clips", "joined", "both"], default="clips")
    q.add_argument("--yes", choices=["all", "confirmed"])
    q.add_argument("--partidas", choices=["relogio", "codigo"])
    q.add_argument("--area-partida", type=_region)
    q.add_argument("--partida-inteira", action="store_true")
    q.set_defaults(run=_export, check=_check_export)
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = _parser()
    a = parser.parse_args(argv)
    if hasattr(a, "check"):
        a.check(parser, a)
    try:
        return a.run(a)
    except (MediaError, ValueError, OSError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
