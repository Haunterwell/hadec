from PySide6.QtGui import QImageReader

from hadec.gui import style


def test_icon_has_every_size():
    reader = QImageReader(style.APP_ICON)
    sizes = set()
    for i in range(reader.imageCount()):
        reader.jumpToImage(i)
        sizes.add(reader.size().width())
    assert {16, 24, 32, 48, 64, 128, 256} <= sizes


def test_app_uses_it(qapp):
    style.apply(qapp)
    icon = qapp.windowIcon()
    assert not icon.isNull()
    image = icon.pixmap(32, 32).toImage()
    assert image.pixelColor(1, 1).name() == "#000000"
    assert image.pixelColor(10, 9).lightness() > 230  # perna do H
    qapp.setStyleSheet("")
