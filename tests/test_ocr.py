import cv2
import numpy as np

from hadec.ocr import Reader


def test_reads_drawn_names():
    img = np.full((60, 260, 3), 40, np.uint8)
    cv2.putText(img, "ALECRIM", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, .5, (255,) * 3, 1)
    boxes = Reader().read(img)
    b = next(b for b in boxes if b.text.upper() == "ALECRIM")
    assert b.x < 30 and 10 < b.y < 45


def test_blank_image():
    assert Reader().read(np.zeros((60, 260, 3), np.uint8)) == []
