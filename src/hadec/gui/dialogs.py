"""Mensagens e perguntas simples."""

from PySide6.QtWidgets import QInputDialog, QMessageBox

from ..i18n import tr

TITLE = "HADEC - Deadlock vod cut"


def show_error(parent, text: str) -> None:
    QMessageBox.warning(parent, TITLE, text)


def show_info(parent, text: str) -> None:
    QMessageBox.information(parent, TITLE, text)


def ask(parent, text: str) -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, TITLE, text, parent=parent)
    yes = box.addButton(tr("common.yes"), QMessageBox.ButtonRole.YesRole)
    box.addButton(tr("common.no"), QMessageBox.ButtonRole.NoRole)
    box.exec()
    return box.clickedButton() is yes


def ask_text(parent, title: str, label: str, text: str) -> str | None:
    value, ok = QInputDialog.getText(parent, title, label, text=text)
    return value if ok else None
