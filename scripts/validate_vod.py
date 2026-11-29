"""Validação em VOD real: grava recortes e textos lidos em samples/out (fora do Git).

Uso: python scripts/validate_vod.py VIDEO --region 0,0.19,0.2,0.18 [--start S --end S --fps 2 --gpu]
"""

import argparse
import csv
import sys
import time
from pathlib import Path

import cv2

from hadec.frames import changed, gpu_works, iter_crops
from hadec.media import keyframe_at_or_before, probe
from hadec.models import Region
from hadec.ocr import Reader


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("video", type=Path)
    p.add_argument("--region", required=True)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--end", type=float)
    p.add_argument("--fps", type=float, default=2)
    p.add_argument("--gpu", action="store_true")
    a = p.parse_args()

    info = probe(a.video)
    end = min(a.end or info.duration, info.duration)
    region = Region(*map(float, a.region.split(",")))
    out = Path("samples/out")
    out.mkdir(parents=True, exist_ok=True)
    print(info)
    print("GPU:", gpu_works(info))
    keys = sorted({round(keyframe_at_or_before(a.video, t), 3)
                   for t in range(int(a.start) + 1, int(min(end, a.start + 60)))})
    print("intervalos entre quadros-chave:", [round(b - x, 2) for x, b in zip(keys, keys[1:])])

    reader, previous, boxes = Reader(), None, []
    reads, frames, ocr_time, begin = 0, 0, 0.0, time.perf_counter()
    with open(out / f"leituras_{a.fps:g}fps.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["tempo", "x", "y", "w", "h", "pontos", "texto"])
        for t, crop in iter_crops(info, region, a.start, end, a.fps, a.gpu):
            frames += 1
            if changed(previous, crop):
                t0 = time.perf_counter()
                boxes, previous = reader.read(crop), crop
                ocr_time += time.perf_counter() - t0
                reads += 1
                if boxes:
                    cv2.imwrite(str(out / f"{t:09.2f}.png"), crop)
            for b in boxes:
                w.writerow([f"{t:.2f}", f"{b.x:.0f}", f"{b.y:.0f}", f"{b.w:.0f}",
                            f"{b.h:.0f}", f"{b.score:.2f}", b.text])
    total = time.perf_counter() - begin
    print(f"{frames} quadros, {reads} leituras, OCR {ocr_time:.1f}s, total {total:.1f}s, "
          f"{(end - a.start) / total:.1f}x o tempo real")


if __name__ == "__main__":
    main()
