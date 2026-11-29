"""Tela de configurações."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from .. import settings as store
from ..cuts import valid_pattern
from ..i18n import notice, tr
from ..media import MediaError
from ..settings import Profile, Settings
from . import dialogs
from .widgets import CalmSpin, choose, combo, decode_options, fit, mode_options, ocr_options, seconds_spin


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._profiles = list(settings.profiles)
        self._last = settings.last_profile
        self._fields = settings.last
        self._output: Path | None = None
        self.setWindowTitle(tr("settings.title"))
        tabs = QTabWidget()
        tabs.setAccessibleName(tr("settings.title"))
        tabs.addTab(self._general(), tr("settings.general"))
        tabs.addTab(self._analysis(), tr("settings.analysis"))
        tabs.addTab(self._profile_tab(), tr("settings.profiles"))
        buttons = QDialogButtonBox()
        self.ok_button = buttons.addButton(tr("common.save"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok_button.setProperty("primary", True)
        self.restore_button = buttons.addButton(tr("settings.restore"),
                                                QDialogButtonBox.ButtonRole.ResetRole)
        buttons.addButton(tr("common.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.restore_button.clicked.connect(self._restore)
        layout = QVBoxLayout(self)
        layout.addWidget(tabs, 1)
        layout.addWidget(buttons)
        fit(self, 640, 560)
        self._load(settings)
        self._fill_profiles()

    # --- abas ---

    def _general(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.language = combo([("Português", "pt"), ("English", "en")], tr("settings.language"))
        self.output = QLineEdit()
        self.output.setReadOnly(True)
        self.output.setAccessibleName(tr("main.output"))
        row = QHBoxLayout()
        row.addWidget(self.output, 1)
        row.addWidget(self._button(tr("common.choose"), self._choose_output))
        self.subfolder = QCheckBox(tr("settings.subfolder"))
        self.before, self.after = seconds_spin(), seconds_spin()
        self.merge = QCheckBox(tr("main.merge"))
        self.mode = combo(mode_options(), tr("main.mode"))
        self.pattern = QLineEdit()
        self.pattern.textChanged.connect(self._check)
        hint = QLabel(tr("settings.pattern_hint"))
        hint.setProperty("muted", True)
        hint.setWordWrap(True)
        self.pattern_error = QLabel(tr("settings.pattern_error"))
        self.pattern_error.setObjectName("problems")
        self.pattern_error.setWordWrap(True)
        form.addRow(tr("settings.language"), self.language)
        form.addRow(tr("main.output"), row)
        form.addRow("", self.subfolder)
        form.addRow(tr("main.before"), self.before)
        form.addRow(tr("main.after"), self.after)
        form.addRow("", self.merge)
        form.addRow(tr("main.mode"), self.mode)
        form.addRow(tr("settings.pattern"), self.pattern)
        form.addRow("", hint)
        form.addRow("", self.pattern_error)
        return page

    def _analysis(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.decode = combo(decode_options(), tr("main.decode"))
        self.ocr = combo(ocr_options(), tr("settings.ocr"))
        ocr_hint = QLabel(tr("settings.ocr_hint"))
        ocr_hint.setProperty("muted", True)
        ocr_hint.setWordWrap(True)
        self.fps = CalmSpin()
        self.fps.setRange(0.5, 60)
        self.fps.setSingleStep(0.5)
        self.fps.setDecimals(1)
        self.tolerance = CalmSpin()
        self.tolerance.setRange(50, 100)
        self.tolerance.setDecimals(0)
        self.tolerance.setToolTip(tr("main.tolerance_hint"))
        self.ignored = QPlainTextEdit()
        self.ignored.setTabChangesFocus(True)
        fps_hint = QLabel(tr("settings.fps_hint"))
        fps_hint.setProperty("muted", True)
        fps_hint.setWordWrap(True)
        form.addRow(tr("main.decode"), self.decode)
        form.addRow(tr("settings.ocr"), self.ocr)
        form.addRow("", ocr_hint)
        form.addRow(tr("settings.fps"), self.fps)
        form.addRow("", fps_hint)
        form.addRow(tr("main.tolerance"), self.tolerance)
        form.addRow(tr("settings.ignored"), self.ignored)
        return page

    def _profile_tab(self) -> QWidget:
        page = QWidget()
        self.profiles = QListWidget()
        self.profiles.setAccessibleName(tr("settings.profiles"))
        self.profiles.currentRowChanged.connect(self._profile_selected)
        self.new_button = self._button(tr("settings.new"), self._new)
        self.rename_button = self._button(tr("settings.rename"), self._rename)
        self.delete_button = self._button(tr("settings.delete"), self._delete)
        self.import_button = self._button(tr("settings.import"), self._import)
        self.export_button = self._button(tr("settings.export"), self._export)
        column = QVBoxLayout()
        for b in (self.new_button, self.rename_button, self.delete_button, self.import_button,
                  self.export_button):
            column.addWidget(b)
        column.addStretch(1)
        both = QHBoxLayout()
        both.addWidget(self.profiles, 1)
        both.addLayout(column)
        hint = QLabel(tr("settings.profiles_hint"))
        hint.setProperty("muted", True)
        hint.setWordWrap(True)
        layout = QVBoxLayout(page)
        layout.addWidget(hint)
        layout.addLayout(both, 1)
        return page

    def _button(self, text: str, action: Callable) -> QPushButton:
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(lambda: action())
        return button

    # --- valores ---

    def _load(self, s: Settings) -> None:
        choose(self.language, s.language)
        self._output = s.output
        self.output.setText(str(s.output) if s.output else "")
        self.subfolder.setChecked(s.subfolder)
        self.before.setValue(s.before)
        self.after.setValue(s.after)
        self.merge.setChecked(s.merge)
        choose(self.mode, s.mode)
        choose(self.decode, s.decode)
        choose(self.ocr, s.ocr)
        self.fps.setValue(s.fps)
        self.tolerance.setValue(s.tolerance)
        self.ignored.setPlainText("\n".join(s.ignored))
        self.pattern.setText(s.pattern)
        self._check()

    def value(self) -> Settings:
        ignored = [x.strip() for x in self.ignored.toPlainText().splitlines() if x.strip()]
        return Settings(self._output, self.subfolder.isChecked(), self.before.value(),
                        self.after.value(), self.merge.isChecked(), self.mode.currentData(),
                        self.decode.currentData(), self.fps.value(), self.tolerance.value(), ignored,
                        self.pattern.text(), self.language.currentData(), list(self._profiles),
                        self._last, self._fields, self.ocr.currentData())

    def _check(self, *_) -> None:
        ok = valid_pattern(self.pattern.text())
        self.pattern_error.setVisible(not ok)
        if hasattr(self, "ok_button"):
            self.ok_button.setEnabled(ok)

    def accept(self) -> None:
        if valid_pattern(self.pattern.text()):
            super().accept()

    def _restore(self) -> None:
        if self.ask(tr("settings.restore_ask")):
            self._load(Settings.defaults())

    def _choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("main.output"), self.output.text())
        if folder:
            self.set_output(Path(folder))

    def set_output(self, folder: Path) -> None:
        self._output = folder
        self.output.setText(str(folder))

    # --- perfis ---

    def _fill_profiles(self, row: int = 0) -> None:
        self.profiles.clear()
        self.profiles.addItems([p.name for p in self._profiles])
        self.profiles.setCurrentRow(min(row, len(self._profiles) - 1))
        self._profile_selected(self.profiles.currentRow())

    def _profile_selected(self, row: int) -> None:
        self.rename_button.setEnabled(row >= 0)
        self.delete_button.setEnabled(row >= 0)
        self.export_button.setEnabled(bool(self._profiles))

    def _ask_name(self, title: str, text: str, others: list[Profile]) -> str | None:
        name = (self.ask_text(title, tr("main.profile_name"), text) or "").strip()
        return store.free_name(name, {p.name for p in others}) if name else None

    def _new(self) -> None:
        name = self._ask_name(tr("settings.new"), "", self._profiles)
        if name:
            self._profiles.append(Profile(name, "", [], self.tolerance.value(), None,
                                          self.before.value(), self.after.value()))
            self._fill_profiles(len(self._profiles) - 1)

    def _rename(self) -> None:
        row = self.profiles.currentRow()
        old = self._profiles[row]
        others = [p for p in self._profiles if p is not old]
        name = self._ask_name(tr("settings.rename"), old.name, others)
        if name:
            self._profiles[row] = replace(old, name=name)
            if self._last == old.name:
                self._last = name
            self._fill_profiles(row)

    def _delete(self) -> None:
        row = self.profiles.currentRow()
        name = self._profiles[row].name
        if self.ask(tr("settings.delete_ask", name=name)):
            del self._profiles[row]
            if self._last == name:
                self._last = None
            self._fill_profiles(row)

    def _import(self) -> None:
        path = self.ask_open()
        if path is None:
            return
        try:
            self._profiles = store.import_profiles(path, self._profiles)
        except MediaError as e:
            self.show_error(notice(e.notice()))
        else:
            self._fill_profiles(len(self._profiles) - 1)

    def _export(self) -> None:
        path = self.ask_save()
        if path is None:
            return
        try:
            store.export_profiles(path, self._profiles)
        except OSError as e:
            self.show_error(tr("main.not_saved", detail=str(e)))

    # --- perguntas (trocadas nos testes) ---

    def ask_open(self) -> Path | None:
        path, _ = QFileDialog.getOpenFileName(self, tr("settings.import"), "",
                                              f"{tr('settings.profiles')} (*.json)")
        return Path(path) if path else None

    def ask_save(self) -> Path | None:
        path, _ = QFileDialog.getSaveFileName(self, tr("settings.export"), "hadec-perfis.json",
                                              f"{tr('settings.profiles')} (*.json)")
        return Path(path) if path else None

    def ask(self, text: str) -> bool:
        return dialogs.ask(self, text)

    def ask_text(self, title: str, label: str, text: str) -> str | None:
        return dialogs.ask_text(self, title, label, text)

    def show_error(self, text: str) -> None:
        dialogs.show_error(self, text)
