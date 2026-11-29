"""Mensagens e perguntas simples."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMessageBox

from ..i18n import tr

TITLE = "HADEC - Deadlock vod cut"


def box(parent, text: str, icon=QMessageBox.Icon.NoIcon) -> QMessageBox:
    message = QMessageBox(icon, TITLE, text, parent=parent)
    message.setTextFormat(Qt.TextFormat.PlainText)  # nomes e caminhos não são HTML
    return message


def _show(message: QMessageBox) -> None:
    message.addButton(tr("common.close"), QMessageBox.ButtonRole.AcceptRole)
    message.exec()
    message.deleteLater()


def show_error(parent, text: str) -> None:
    _show(box(parent, text, QMessageBox.Icon.Warning))


def show_info(parent, text: str) -> None:
    _show(box(parent, text, QMessageBox.Icon.Information))


def ask(parent, text: str) -> bool:
    message = box(parent, text, QMessageBox.Icon.Question)
    yes = message.addButton(tr("common.yes"), QMessageBox.ButtonRole.YesRole)
    no = message.addButton(tr("common.no"), QMessageBox.ButtonRole.NoRole)
    message.setEscapeButton(no)
    message.exec()
    answer = message.clickedButton() is yes
    message.deleteLater()
    return answer


def ask_text(parent, title: str, label: str, text: str) -> str | None:
    value, ok = QInputDialog.getText(parent, title, label, text=text)
    return value if ok else None
