"""Configurações do usuário e perfis de streamer."""

import ctypes
import json
import math
import os
import shutil
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

from .cuts import DEFAULT_PATTERN, MAX_SECONDS, valid_pattern
from .feed import DEFAULT_IGNORED
from .media import MediaError
from .models import Region
from .names import DEFAULT_TOLERANCE

VERSION = 1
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


@dataclass(frozen=True)
class Settings:
    output: Path | None = None
    subfolder: bool = False
    before: float = 8.0
    after: float = 4.0
    merge: bool = True
    mode: str = "clips"
    decode: str = "auto"
    fps: float = 2.0
    tolerance: float = DEFAULT_TOLERANCE
    ignored: list[str] = field(default_factory=lambda: list(DEFAULT_IGNORED))
    pattern: str = DEFAULT_PATTERN
    language: str = "en"
    profiles: list[Profile] = field(default_factory=list)
    last_profile: str | None = None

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

def _number(low: float, high: float):
    def read(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError
        if not low <= v <= high:
            raise ValueError
        return float(v)
    return read


def _seconds(v):
    return round(_number(0, MAX_SECONDS)(v) * 2) / 2


def _choice(*options):
    def read(v):
        if v not in options:
            raise ValueError
        return v
    return read


def _bool(v):
    if not isinstance(v, bool):
        raise ValueError
    return v


def _text(v):
    if not isinstance(v, str):
        raise ValueError
    return v


def _texts(v):
    if not isinstance(v, list):
        raise ValueError
    return [_text(x) for x in v]


def _pattern(v):
    if not valid_pattern(_text(v)):
        raise ValueError
    return v


def _optional(read):
    return lambda v: None if v is None else read(v)


def _region(v) -> Region:
    unit = _number(0, 1)
    r = Region(unit(v["x"]), unit(v["y"]), unit(v["w"]), unit(v["h"]))
    if r.w <= 0 or r.h <= 0:
        raise ValueError
    return r


_tolerance = _number(50, 100)


def _profile(v) -> Profile:
    if not _text(v["name"]).strip():
        raise ValueError
    return Profile(v["name"], _text(v["nickname"]), _texts(v["aliases"]), _tolerance(v["tolerance"]),
                   _optional(_region)(v["region"]), _seconds(v["before"]), _seconds(v["after"]))


_READERS = {
    "output": _optional(lambda v: Path(_text(v))), "subfolder": _bool, "before": _seconds,
    "after": _seconds, "merge": _bool, "mode": _choice("clips", "joined", "both"),
    "decode": _choice("auto", "gpu", "cpu"), "fps": _number(0.5, 60), "tolerance": _tolerance,
    "ignored": _texts, "pattern": _pattern, "language": _choice("pt", "en"),
    "profiles": lambda v: [_profile(x) for x in v], "last_profile": _optional(_text),
}


def load(path: Path) -> tuple[Settings, bool]:
    settings = Settings.defaults()
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return settings, False
    except (OSError, UnicodeDecodeError):
        text = None
    try:
        data = json.loads(text) if text is not None else None
        if not isinstance(data, dict) or data.get("version") != VERSION:
            raise ValueError
    except ValueError:
        try:
            shutil.copyfile(path, Path(path).with_name(Path(path).name + ".bak"))
        except OSError:
            pass
        return settings, True
    for f in fields(Settings):
        if f.name in data:
            try:
                settings = replace(settings, **{f.name: _READERS[f.name](data[f.name])})
            except (ValueError, KeyError, TypeError):
                pass
    return settings, False


def save(path: Path, settings: Settings) -> None:
    data = asdict(settings) | {"version": VERSION}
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
    except (OSError, ValueError, KeyError, TypeError) as e:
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
