"""Gera dist/HADEC e dist/HADEC-Setup-<versão>.exe.

Uso: .venv/Scripts/python installer/build.py [--selftest]
Precisa do PyInstaller (no ambiente ou em vendor/build-tools) e do Inno Setup 6.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP = DIST / "HADEC"
FFMPEG = ["ffmpeg.exe", "ffprobe.exe", "*.dll"]
DEVELOPMENT = {"pip", "pytest", "pytest-qt", "pluggy", "iniconfig", "pygments", "hadec", "packaging",
               "pyside6_pdf", "pyside6_webengine", "colorama"}
LICENSE = re.compile(r"licen[cs]e|copying|notice", re.I)


def copy_licenses() -> None:
    target = APP / "licenses"
    target.mkdir()
    shutil.copy(ROOT / "LICENSE", target / "LICENSE.txt")
    shutil.copy(ROOT / "installer" / "NOTICES.txt", target)
    for f in (ROOT / "installer" / "licenses").iterdir():
        shutil.copy(f, target)
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")
    missing = []
    for d in distributions():
        name = d.metadata["Name"]
        if name.lower() in DEVELOPMENT or "build-tools" in str(d.locate_file("")):
            continue
        found = [f for f in d.files or [] if LICENSE.search(f.name) and f.suffix.lower() not in (".py", ".pyc")
                 and d.locate_file(f).is_file()]
        for n, f in enumerate(found):
            shutil.copy(d.locate_file(f), target / f"{name}-{n}-{Path(f.name).stem}.txt")
        if not found:
            missing.append(f"{name} {d.version}: {d.metadata['License'] or d.metadata['License-Expression']}")
    if missing:
        (target / "outras-others.txt").write_text("\n".join(sorted(missing)) + "\n", encoding="utf-8")


def copy_ffmpeg() -> None:
    target = APP / "vendor" / "ffmpeg" / "bin"
    target.mkdir(parents=True)
    for pattern in FFMPEG:
        for f in (ROOT / "vendor" / "ffmpeg" / "bin").glob(pattern):
            shutil.copy(f, target)
    if not (target / "ffmpeg.exe").is_file():
        sys.exit("FFmpeg não encontrado em vendor/ffmpeg/bin")


def inno_setup() -> Path:
    for base in ("LOCALAPPDATA", "ProgramFiles(x86)", "ProgramFiles"):
        folder = Path(os.environ.get(base, "")) / ("Programs" if base == "LOCALAPPDATA" else "")
        if (folder / "Inno Setup 6" / "ISCC.exe").is_file():
            return folder / "Inno Setup 6" / "ISCC.exe"
    sys.exit("Inno Setup 6 não encontrado")


def main() -> None:
    version = re.search(r'^version = "(.+?)"', (ROOT / "pyproject.toml").read_text("utf-8"), re.M)[1]
    tools = [str(p) for p in [ROOT / "vendor" / "build-tools"] if p.is_dir()]
    env = os.environ | {"PYTHONPATH": os.pathsep.join(tools)}
    env.pop("HADEC_SELFTEST", None)
    if "--selftest" in sys.argv:
        env["HADEC_SELFTEST"] = "1"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
                    str(ROOT / "installer" / "hadec.spec")], check=True, env=env, cwd=ROOT)
    copy_ffmpeg()
    copy_licenses()
    subprocess.run([str(inno_setup()), "/Qp", f"/DVersion={version}", str(ROOT / "installer" / "hadec.iss")],
                   check=True)
    setup = DIST / f"HADEC-Setup-{version}.exe"
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    (DIST / f"{setup.name}.sha256").write_text(f"{digest} *{setup.name}\n", encoding="ascii")
    print(setup, f"{setup.stat().st_size / 1e6:.0f} MB", digest)


if __name__ == "__main__":
    main()
