"""Leitura do killfeed com RapidOCR, sem internet."""

import cv2
import numpy as np
from rapidocr import RapidOCR

from .models import TextBox


class Reader:
    def __init__(self, scale: float = 3.0):
        self.scale = scale
        self._engine = RapidOCR(params={"Global.log_level": "critical", "Global.use_cls": False})

    def read(self, image: np.ndarray) -> list[TextBox]:
        big = cv2.resize(image, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_CUBIC)
        out = self._engine(big, use_det=True, use_cls=False, use_rec=True)
        if out.boxes is None or out.txts is None:
            return []
        boxes = []
        for points, text, score in zip(out.boxes, out.txts, out.scores):
            left, top = np.min(points, axis=0) / self.scale
            right, bottom = np.max(points, axis=0) / self.scale
            boxes.append(TextBox(text, float(left), float(top), float(right - left),
                                 float(bottom - top), float(score)))
        return boxes
