import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QLocale

from hadec import i18n


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Nada dos testes toca a configuração real do usuário."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    i18n.set_language("pt")
    QLocale.setDefault(QLocale("pt_BR"))
    yield
    i18n.set_language("pt")
