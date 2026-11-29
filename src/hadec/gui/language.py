"""Idioma dos textos do programa, dos textos do próprio Qt e dos números."""

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from ..i18n import set_language

_LOCALES = {"pt": QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil),
            "en": QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)}
_FILES = {"pt": "qtbase_pt_BR", "en": "qtbase_en"}
_translator: QTranslator | None = None


def apply_language(language: str) -> None:
    global _translator
    set_language(language)
    locale = _LOCALES[language]
    locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
    QLocale.setDefault(locale)
    release_language()
    _translator = QTranslator()
    _translator.load(_FILES[language], QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    QApplication.installTranslator(_translator)


def release_language() -> None:
    """Solta o tradutor; precisa acontecer antes de o QApplication ser destruído."""
    global _translator
    if _translator is not None:
        QApplication.removeTranslator(_translator)
        _translator = None
