"""Configurações do usuário e perfis de streamer."""

import ctypes
import json
import os
import shutil
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from .checks import BAD, boolean, choice, number, optional, region, seconds, text, texts
from .cuts import DEFAULT_PATTERN, valid_pattern
from .feed import ADDED_IGNORED, DEFAULT_IGNORED
from .media import MediaError
from .matches import CLOCK, CODE, MatchArea
from .models import Region
from .names import DEFAULT_TOLERANCE

VERSION = 1
_IGNORED_VERSION = 2  # 2: entrou ADDED_IGNORED
_PROFILES = "hadec-profiles"
_PORTUGUESE = 0x16


@dataclass(frozen=True)
class Profile:
    name: str
    nickname: str
    aliases: list[str]
    tolerance: float
    region: Region | None
    before: float
    after: float
    split: bool = False
    match_area: MatchArea | None = None
    championship: bool = False
    players: list[list[str]] = field(default_factory=list)


@dataclass(frozen=True)
class Settings:
    output: Path | None = None
    subfolder: bool = False
    before: float = 8.0
    after: float = 4.0
    merge: bool = True
    mode: str = "clips"
    fps: float = 2.0
    tolerance: float = DEFAULT_TOLERANCE
    ignored: list[str] = field(default_factory=lambda: list(DEFAULT_IGNORED))
    pattern: str = DEFAULT_PATTERN
    language: str = "en"
    profiles: list[Profile] = field(default_factory=list)
    last_profile: str | None = None
    last: Profile | None = None  # campos do jogador ao fechar
    ocr: str = "cpu"
    whole_match: bool = False

    @staticmethod
    def defaults() -> "Settings":
        return Settings(language=_system_language())


def _system_language() -> str:
    try:
        return "pt" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == _PORTUGUESE else "en"
    except (AttributeError, OSError):
        return "en"


def data_folder() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "HADEC"


def settings_path() -> Path:
    return data_folder() / "settings.json"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


# --- leitura campo a campo: o que for inválido volta ao padrão ---

def match_area(v) -> MatchArea:
    return MatchArea(choice(CLOCK, CODE)(v["kind"]), region(v["region"]))


def _pattern(v):
    if not valid_pattern(text(v)):
        raise ValueError
    return v


_tolerance = number(50, 100)


def _profile(v) -> Profile:
    if not text(v["name"]).strip():
        raise ValueError
    return Profile(v["name"], text(v["nickname"]), texts(v["aliases"]), _tolerance(v["tolerance"]),
                   optional(region)(v["region"]), seconds(v["before"]), seconds(v["after"]),
                   boolean(v.get("split", False)), optional(match_area)(v.get("match_area")),
                   boolean(v.get("championship", False)), players(v.get("players", [])))


def players(v) -> list[list[str]]:
    """Lista de jogadores: cada um com pelo menos um nome."""
    if not isinstance(v, list):
        raise ValueError
    found = [texts(p) for p in v]
    if not all(p and all(n.strip() for n in p) for p in found):
        raise ValueError
    return found


def _folder(v) -> Path:
    path = Path(text(v))
    if not path.is_absolute():
        raise ValueError
    return path


_READERS = {
    "output": optional(_folder), "subfolder": boolean, "before": seconds,
    "after": seconds, "merge": boolean, "mode": choice("clips", "joined", "both"),
    "fps": number(0.5, 60), "tolerance": _tolerance,
    "ignored": texts, "pattern": _pattern, "language": choice("pt", "en"),
    "last_profile": optional(text), "last": optional(_profile), "ocr": choice("cpu", "gpu"),
    "whole_match": boolean,
}


def load(path: Path, attempts: int = 4) -> tuple[Settings, bool]:
    """Lê as configurações; o segundo valor diz se algo foi descartado (o original vira .bak).

    Lança OSError se o arquivo existe e não pôde ser lido ou copiado: aí não se deve gravar por cima.
    """
    path = Path(path)
    data = None
    try:
        data = json.loads(_read(path, attempts))
    except FileNotFoundError:
        return Settings.defaults(), False
    except (ValueError, RecursionError):
        pass
    settings, lost = Settings.defaults(), True
    if isinstance(data, dict) and data.get("version") == VERSION:
        settings, lost = _settings(data)
    if lost:
        shutil.copyfile(path, path.with_name(path.name + ".bak"))
    return settings, lost


def _read(path: Path, attempts: int) -> str:
    for left in range(attempts - 1, -1, -1):
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise
        except OSError:  # o antivírus pode segurar o arquivo por um instante
            if not left:
                raise
            time.sleep(0.2)
    raise AssertionError


def _settings(data: dict) -> tuple[Settings, bool]:
    settings, lost = Settings.defaults(), False
    for name, read in _READERS.items():
        if name in data:
            try:
                settings = replace(settings, **{name: read(data[name])})
            except BAD:
                lost = True
    profiles = data.get("profiles", [])
    if not isinstance(profiles, list):
        profiles, lost = [], True
    good = []
    for p in profiles:
        try:
            good.append(_profile(p))
        except BAD:
            lost = True
    if "ignored" in data and data.get("ignored_version") != _IGNORED_VERSION:
        # só o que é novo: o que o usuário apagou continua apagado
        new = [x for x in ADDED_IGNORED if x not in settings.ignored]
        settings = replace(settings, ignored=[*settings.ignored, *new])
    return replace(settings, profiles=good), lost


def save(path: Path, settings: Settings) -> None:
    data = asdict(settings) | {"version": VERSION, "ignored_version": _IGNORED_VERSION}
    data["output"] = str(settings.output) if settings.output else None
    write_json(Path(path), data)


def export_profiles(path: Path, profiles: list[Profile]) -> None:
    write_json(Path(path), {"version": VERSION, "kind": _PROFILES,
                            "profiles": [asdict(p) for p in profiles]})


def import_profiles(path: Path, existing: list[Profile]) -> list[Profile]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["kind"] != _PROFILES or data["version"] != VERSION:
            raise ValueError
        new = [_profile(p) for p in data["profiles"]]
    except (OSError, *BAD) as e:
        raise MediaError(f"{Path(path).name} não é um arquivo de perfis válido", "bad_project",
                         name=Path(path).name) from e
    result = list(existing)
    for p in new:
        result.append(replace(p, name=free_name(p.name, {x.name for x in result})))
    return result


def free_name(name: str, used: set[str]) -> str:
    candidate, n = name, 2
    while candidate in used:
        candidate = f"{name} ({n})"
        n += 1
    return candidate
