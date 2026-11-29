# PyInstaller, modo pasta: as bibliotecas LGPL podem ser trocadas pelo usuário.
import os
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                 StringTable, VarFileInfo, VarStruct, VSVersionInfo)

ROOT = Path(SPECPATH).parent
ICONS = ROOT / "src" / "hadec" / "gui" / "icons"
VERSION = re.search(r'^version = "(.+?)"', (ROOT / "pyproject.toml").read_text("utf-8"), re.M)[1]
NUMBERS = tuple([*map(int, VERSION.split(".")), 0, 0, 0][:4])
EXCLUDED = ["tkinter", "PIL.ImageTk", "pytest", "IPython", "matplotlib", "setuptools", "pip",
            "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf"]
# o RapidOCR baixa modelos que faltam; aqui vão todos os que o HADEC usa
DATA = collect_data_files("rapidocr", includes=["**/*.yaml", "models/*det_small*", "models/*rec_small*"])
DATA += [(str(f), "hadec/gui/icons") for f in ICONS.iterdir()]
# partes pesadas que o HADEC não usa
UNUSED = re.compile(r"opencv_videoio_ffmpeg|opengl32sw|Qt6(Pdf|Quick|Qml|VirtualKeyboard|WebEngine)"
                    r"|plugins.(sqldrivers|qmltooling|designer|platforminputcontexts)", re.I)
LANGUAGES = re.compile(r"translations.(?!qtbase_(en|pt_BR)\.qm)", re.I)


def keep(entries):
    return [e for e in entries if not UNUSED.search(e[0]) and not LANGUAGES.search(e[0])]


def program(script, name, icon=None):
    a = Analysis([str(ROOT / "installer" / script)], pathex=[str(ROOT / "src")], datas=DATA,
                 hiddenimports=["rapidocr.inference_engine.onnxruntime"], excludes=EXCLUDED)
    strings = {"CompanyName": "Haunterwell", "FileDescription": "HADEC - Deadlock vod cut",
               "FileVersion": VERSION, "ProductName": "HADEC - Deadlock vod cut",
               "ProductVersion": VERSION, "LegalCopyright": "MIT License",
               "OriginalFilename": f"{name}.exe"}
    info = VSVersionInfo(ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS), kids=[
        StringFileInfo([StringTable("040904B0", [StringStruct(*i) for i in strings.items()])]),
        VarFileInfo([VarStruct("Translation", [0x409, 1200])])])
    exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name, console=False, upx=False,
              icon=icon, version=info)
    return [exe, keep(a.binaries), keep(a.datas)]


parts = program("run.py", "HADEC", str(ICONS / "hadec.ico"))
if os.environ.get("HADEC_SELFTEST"):
    parts += program("selftest.py", "selftest")
COLLECT(*parts, name="HADEC", upx=False)
