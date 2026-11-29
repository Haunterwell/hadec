"""Peças pequenas usadas por várias telas."""

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap, QValidator
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QLabel, QWidget

from ..cuts import MAX_SECONDS
from ..i18n import tr


def clock(seconds: float) -> str:
    s, tenths = divmod(round(seconds * 10), 10)
    text = f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}"
    return f"{text}.{tenths}" if tenths else text


def _seconds(text: str) -> float:
    parts = text.strip().replace(",", ".").split(":")
    if len(parts) > 3:
        raise ValueError(text)
    total = 0.0
    for part in parts:
        total = total * 60 + float(part)
    return total


class _Calm:
    """Rolar a página não pode mudar um campo que não está em uso."""

    def wheelEvent(self, event) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class CalmSpin(_Calm, QDoubleSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineEdit().setTextMargins(4, 0, 0, 0)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)


class CalmCombo(_Calm, QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)


class TimeSpin(CalmSpin):
    """Horário no formato h:mm:ss; aceita também mm:ss ou só segundos."""

    def __init__(self, maximum: float = 0.0, parent=None):
        super().__init__(parent)
        self.setDecimals(3)
        self.setMaximum(maximum)
        self.setKeyboardTracking(False)

    def textFromValue(self, value: float) -> str:
        return clock(value)

    def valueFromText(self, text: str) -> float:
        try:
            return _seconds(text)
        except ValueError:
            return self.value()

    def validate(self, text: str, pos: int):
        if any(c not in "0123456789:., " for c in text):
            return QValidator.State.Invalid, text, pos
        try:
            ok = _seconds(text) <= self.maximum() + 0.1
        except ValueError:
            ok = False
        return (QValidator.State.Acceptable if ok else QValidator.State.Intermediate), text, pos

    def fixup(self, text: str) -> str:
        try:
            return clock(min(_seconds(text), self.maximum()))
        except ValueError:
            return clock(self.value())


class SecondsSpin(CalmSpin):
    def valueFromText(self, text: str) -> float:
        return round(super().valueFromText(text) * 2) / 2


def seconds_spin(value: float = 0.0) -> CalmSpin:
    """Segundos antes/depois: 0 a 60 em passos de 0,5."""
    spin = SecondsSpin()
    spin.setRange(0, MAX_SECONDS)
    spin.setSingleStep(0.5)
    spin.setDecimals(1)
    spin.setSuffix(" s")
    spin.setValue(value)
    return spin


def combo(options: list[tuple[str, object]], name: str) -> QComboBox:
    box = CalmCombo()
    for text, data in options:
        box.addItem(text, data)
    box.setAccessibleName(name)
    return box


def choose(box: QComboBox, data) -> None:
    box.setCurrentIndex(max(0, box.findData(data)))


def mode_options() -> list[tuple[str, str]]:
    return [(tr("mode.clips"), "clips"), (tr("mode.joined"), "joined"), (tr("mode.both"), "both")]


def ocr_options() -> list[tuple[str, str]]:
    return [(tr("ocr.cpu"), "cpu"), (tr("ocr.gpu"), "gpu")]


def decode_options() -> list[tuple[str, str]]:
    return [(tr("decode.auto"), "auto"), (tr("decode.gpu"), "gpu"), (tr("decode.cpu"), "cpu")]


def plain(text: str = "") -> QLabel:
    """Rótulo para nomes e caminhos, que nunca são HTML."""
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def fit(window: QWidget, width: int, height: int, centre: bool = False) -> None:
    """Define o tamanho sem passar da área útil da tela (com folga para a moldura)."""
    area = window.screen().availableGeometry()
    width, height = min(width, area.width() - 16), min(height, area.height() - 48)
    window.resize(width, height)
    if centre:
        window.move(area.x() + (area.width() - width) // 2, area.y() + (area.height() - height - 32) // 2)


def to_pixmap(image: np.ndarray) -> QPixmap:
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    # copy(): o QImage não guarda a memória do numpy
    return QPixmap.fromImage(QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy())
