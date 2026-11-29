"""Usado só para conferir o pacote: não vai no instalador.

selftest.exe VIDEO NICK X,Y,W,H INICIO FIM cpu|gpu PASTA SAIDA
"""
import sys
import time
import traceback
from pathlib import Path

video, nick, area, start, end, device, folder, out = sys.argv[1:]
log = open(out, "w", encoding="utf-8")
try:
    from hadec.analyze import Options, analyze
    from hadec.cuts import plan_cuts
    from hadec.export import export
    from hadec.feed import DEFAULT_IGNORED
    from hadec.media import find_tool, probe
    from hadec.models import Region
    from hadec.ocr import Reader

    began = time.time()
    info = probe(Path(video))
    options = Options([nick], Region(*map(float, area.split(","))), float(start),
                      min(float(end), info.duration), 2.0, 80.0, DEFAULT_IGNORED)
    result = analyze(info, options, Reader(device=device), lambda p: None, lambda: False)
    print(find_tool("ffmpeg"), file=log)
    print(device, result.completed, [w.code for w in result.warnings],
          f"{time.time() - began:.0f}s", file=log)
    for k in result.kills:
        print(round(k.time, 1), k.target, file=log)
    cuts = plan_cuts([(k, 8, 4) for k in result.kills], info.duration, True)
    report = export(info, cuts, nick, Path(folder), True, False, lambda p: None, lambda: False)
    print([f.name for f in report.files], report.failures, report.warnings, file=log)
except BaseException:
    traceback.print_exc(file=log)
log.close()
