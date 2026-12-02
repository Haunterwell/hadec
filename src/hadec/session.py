"""Estado de uma análise: o que falta preencher, quais kills cortar e onde salvar."""

import hashlib
import json
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from .analyze import Options, Result
from .checks import BAD, boolean, number, optional, region, text, texts
from .cuts import MAX_SECONDS, Cut, plan_cuts, safe_name
from .export import MatchJob
from .matches import Mark, MatchArea, find_matches
from .media import MediaError
from .models import Kill, Region, VideoInfo
from .project import dump, parse, parse_kill
from .settings import Profile, Settings, data_folder, match_area, write_json

VERSION = 1
_KIND = "hadec-session"


@dataclass
class Item:
    kill: Kill
    before: float
    after: float
    selected: bool
    manual: bool = False
    own_before: bool = False  # ajustado só nesta kill
    own_after: bool = False


def can_write(folder: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def _fields(p: dict) -> Profile:
    return Profile("", text(p["nickname"]), texts(p["aliases"]), number(0, 100)(p["tolerance"]),
                   optional(region)(p["region"]), number(0, MAX_SECONDS)(p["before"]),
                   number(0, MAX_SECONDS)(p["after"]), boolean(p.get("split", False)),
                   optional(match_area)(p.get("match_area")))


def _item(i: dict, video: VideoInfo) -> Item:
    return Item(parse_kill(i["kill"], video), number(0, MAX_SECONDS)(i["before"]),
                number(0, MAX_SECONDS)(i["after"]), boolean(i["selected"]), boolean(i["manual"]),
                boolean(i["own_before"]), boolean(i["own_after"]))


class Session:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.video: VideoInfo | None = None
        self.start = 0.0
        self.end = 0.0
        self.nickname = ""
        self.aliases: list[str] = []
        self.region: Region | None = None
        self.split = False
        self.match_area: MatchArea | None = None
        self.tolerance = settings.tolerance
        self.before = settings.before
        self.after = settings.after
        self.result: Result | None = None
        self.items: list[Item] = []
        self.analyzed: Options | None = None
        self._writable: tuple[Path, bool] | None = None

    # --- preenchimento ---

    def set_video(self, info: VideoInfo) -> None:
        self.video = info
        self.start, self.end = 0.0, info.duration
        self.result, self.items, self.analyzed = None, [], None

    def apply_profile(self, p: Profile) -> None:
        self.nickname, self.aliases, self.tolerance = p.nickname, list(p.aliases), p.tolerance
        self.region = p.region
        self.split, self.match_area = p.split, p.match_area
        self.set_seconds(p.before, p.after)

    def set_seconds(self, before: float, after: float) -> None:
        """Troca os segundos padrão, sem mexer nas kills já ajustadas uma a uma."""
        for i in self.items:
            i.before = i.before if i.own_before else before
            i.after = i.after if i.own_after else after
        self.before, self.after = before, after

    def to_profile(self, name: str) -> Profile:
        return Profile(name, self.nickname, list(self.aliases), self.tolerance, self.region,
                       self.before, self.after, self.split, self.match_area)

    def video_missing(self) -> bool:
        return self.video is None or not self.video.path.is_file()

    def problems(self, quick: bool = False) -> list[str]:
        """O que impede analisar; `quick` reaproveita o último teste de gravação da pasta."""
        found = []
        if self.video_missing():
            found.append("no_video")
        elif not 0 <= self.start < self.end <= self.video.duration + 0.5:
            found.append("bad_range")
        if not self.nickname.strip():
            found.append("no_nickname")
        if self.region is None:
            found.append("no_region")
        if self.split and self.match_area is None:
            found.append("no_match_area")
        output = self.settings.output
        if output is None or not output.is_dir():
            found.append("no_output")
        elif not self._can_write(output, quick):
            found.append("output_not_writable")
        return found

    def _can_write(self, output: Path, quick: bool) -> bool:
        if not (quick and self._writable and self._writable[0] == output):
            self._writable = output, can_write(output)
        return self._writable[1]

    def options(self) -> Options:
        names = list(dict.fromkeys(n.strip() for n in [self.nickname, *self.aliases] if n.strip()))
        s = self.settings
        return Options(names, self.region, self.start, min(self.end, self.video.duration), s.fps,
                       self.tolerance, list(s.ignored))

    # --- resultado ---

    def set_result(self, result: Result, options: Options | None = None) -> None:
        self.result = result
        self.analyzed = options or self.options()
        self.items = [Item(k, self.before, self.after, k.confirmed) for k in result.kills]

    @property
    def player(self) -> str:
        return self.analyzed.names[0] if self.analyzed else self.nickname.strip()

    def adjust(self, item: Item, name: str, value: float) -> None:
        """Muda os segundos de uma kill só; ela deixa de seguir o padrão."""
        setattr(item, name, value)
        setattr(item, f"own_{name}", True)

    def edited(self) -> bool:
        """Há algo feito à mão que se perderia com outra análise?"""
        return any(i.manual or i.own_before or i.own_after or i.selected != i.kill.confirmed
                   for i in self.items)

    def add_manual(self, time: float) -> Item:
        time = min(max(0.0, time), self.video.duration)
        item = Item(Kill(time, self.player, "", True, 0, 100.0), self.before, self.after, True, True)
        self.items.append(item)
        self.items.sort(key=lambda i: i.kill.time)
        return item

    def remove_manual(self, item: Item) -> None:
        if not item.manual:
            raise ValueError("só kills adicionadas à mão podem ser removidas")
        self.items = [i for i in self.items if i is not item]

    def select(self, which: str) -> list[Item]:
        if which == "all":
            return list(self.items)
        if which == "confirmed":
            return [i for i in self.items if i.kill.confirmed]
        return [i for i in self.items if i.selected]

    def cuts(self, items: list[Item]) -> list[Cut]:
        return plan_cuts([(i.kill, i.before, i.after) for i in items], self.video.duration,
                         self.settings.merge)

    def match_jobs(self, items: list[Item], look: Callable[[float], Mark | None], kind: str,
                   cancelled: Callable[[], bool]) -> list[MatchJob]:
        """Separa as kills por partida; os cortes são planejados dentro de cada uma."""
        matches = find_matches([i.kill.time for i in items], look, kind, self.video.duration,
                               cancelled)
        return [MatchJob(m, self.cuts([items[i] for i in m.members])) for m in matches]

    def clip_count(self, which: str) -> int:
        return len(self.cuts(self.select(which)))

    def output_folder(self) -> Path:
        folder = self.settings.output
        if self.settings.subfolder:
            folder = folder / (safe_name(self.video.path.stem, 100) or "vod")
        return folder

    # --- arquivo da análise ---

    def file(self) -> Path:
        a = self.analyzed
        key = f"{self.video.path}|{a.names[0]}|{a.start:.1f}|{a.end:.1f}".casefold()
        digest = hashlib.sha256(key.encode()).hexdigest()[:8]
        name = safe_name(self.video.path.stem, 100) or "vod"
        return data_folder() / "analises" / f"{name}-{digest}.json"

    def save(self) -> Path:
        if self.result is None:
            raise ValueError("não há análise para salvar")
        path = self.file()
        write_json(path, {
            "version": VERSION, "kind": _KIND,
            "project": dump(self.video, self.analyzed, self.result),
            "profile": asdict(self.to_profile("")),
            "items": [asdict(i) for i in self.items],
        })
        return path

    @staticmethod
    def open(path: Path, settings: Settings) -> "Session":
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if data["kind"] != _KIND or data["version"] != VERSION:
                raise ValueError
            s = Session(settings)
            s.video, s.analyzed, s.result = parse(data["project"])
            if not s.video.path.is_absolute() or not isinstance(data["items"], list):
                raise ValueError
            s.apply_profile(_fields(data["profile"]))
            s.start, s.end = s.analyzed.start, s.analyzed.end
            s.items = [_item(i, s.video) for i in data["items"]]
            return s
        except (OSError, *BAD) as e:
            raise MediaError(f"{Path(path).name} não é uma análise válida", "bad_project",
                             name=Path(path).name) from e

    def relocate(self, info: VideoInfo) -> None:
        if abs(info.duration - self.video.duration) > 1.0:
            raise MediaError(f"{info.path.name} não parece ser a mesma VOD", "wrong_video",
                             name=info.path.name)
        self.video = info
