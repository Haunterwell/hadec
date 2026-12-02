"""Cores e tema escuro."""

from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase, QIcon, QPalette
from PySide6.QtWidgets import QApplication

DEEP = "#0d1012"
BACK = "#14181b"
PANEL = "#1b2125"
FIELD = "#232b30"
SELECTED = "#2f383e"
BORDER = "#6b7a83"
LINE = "#333d43"
TEXT = "#e8ecee"
MUTED = "#a9b6bd"
DISABLED = "#8b979e"
ACCENT = "#e0a94a"
ACCENT_HOVER = "#eebd68"
ACCENT_SOFT = "#30e0a94a"
ON_ACCENT = "#1a1408"
PROGRESS = "#7a5a22"
GOOD = "#7fd08a"
WARN = "#f0c060"
BAD = "#ff9a91"

_ICONS = (Path(__file__).parent / "icons").as_posix()
APP_ICON = f"{_ICONS}/hadec.ico"


def icon_path(name: str) -> str:
    return f"{_ICONS}/{name}.svg"


SHEET = f"""
* {{ font-size: 10pt; }}
QToolTip {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
QLabel[muted="true"] {{ color: {MUTED}; }}
QLabel#problems {{ color: {WARN}; }}
QLabel#question {{ font-size: 13pt; }}

QGroupBox {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px;
             margin-top: 22px; padding: 4px; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px; }}
QFrame#card QLabel {{ background: transparent; }}
QLabel[section="true"] {{ color: {MUTED}; font-size: 8.5pt; font-weight: 600; }}
QLabel#title {{ font-size: 15pt; font-weight: 700; }}

QGroupBox::title {{ subcontrol-origin: margin; left: 2px; top: 2px; color: {MUTED};
                    font-weight: 600; }}

QLineEdit, QPlainTextEdit, QDoubleSpinBox, QComboBox, QListWidget, QTableWidget {{
    background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER}; border-radius: 8px;
    selection-background-color: {ACCENT}; selection-color: {ON_ACCENT}; }}
QLineEdit, QDoubleSpinBox, QComboBox {{ padding: 5px 7px; min-height: 18px; }}
QDoubleSpinBox {{ padding: 4px 22px 4px 7px; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; width: 20px;
    border: 0; background: transparent; }}
QDoubleSpinBox::up-button {{ subcontrol-position: top right; }}
QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; }}
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{ background: {SELECTED}; }}
QDoubleSpinBox::up-arrow {{ image: url("{_ICONS}/up.svg"); width: 10px; height: 10px; }}
QDoubleSpinBox::down-arrow {{ image: url("{_ICONS}/down.svg"); width: 10px; height: 10px; }}
QComboBox {{ padding-right: 24px; }}
QComboBox::drop-down {{ subcontrol-origin: border; subcontrol-position: center right; width: 24px;
    border: 0; }}
QComboBox::down-arrow {{ image: url("{_ICONS}/down.svg"); width: 12px; height: 12px; }}
QLineEdit {{ placeholder-text-color: {MUTED}; }}
QLineEdit:read-only {{ background: {PANEL}; }}
QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QComboBox:focus,
QListWidget:focus, QTableWidget:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    color: {DISABLED}; border-color: {LINE}; background: {PANEL}; }}
QComboBox QAbstractItemView {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER};
    selection-background-color: {SELECTED}; selection-color: {TEXT}; }}

QPushButton {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 8px; padding: 6px 14px; min-height: 18px; }}
QPushButton[small="true"] {{ padding: 6px 7px; }}
QPushButton:hover {{ background: {SELECTED}; }}
QPushButton:pressed {{ background: {DEEP}; }}
QPushButton:focus {{ border: 2px solid {ACCENT}; padding: 5px 13px; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {LINE}; background: {PANEL}; }}
QPushButton[primary="true"] {{ background: {ACCENT}; color: {ON_ACCENT}; border-color: {ACCENT};
    font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[primary="true"]:focus {{ border: 2px solid {TEXT}; }}
QPushButton[segment="true"] {{ padding: 5px 12px; border-color: {LINE}; }}
QPushButton[segment="true"]:checked {{ background: {ACCENT_SOFT}; color: {ACCENT_HOVER};
    border-color: {ACCENT}; }}
QPushButton[primary="true"]:disabled {{ background: {PANEL}; color: {DISABLED};
    border-color: {LINE}; }}

QCheckBox {{ spacing: 8px; padding: 3px; border: 1px solid transparent; border-radius: 4px; }}
QCheckBox:focus {{ border-color: {ACCENT}; }}
QCheckBox::indicator, QTableWidget::indicator {{ width: 15px; height: 15px; border: 1px solid {BORDER};
    border-radius: 3px; background: {DEEP}; }}
QCheckBox::indicator:checked, QTableWidget::indicator:checked {{ background: {ACCENT};
    border-color: {ACCENT}; image: url("{_ICONS}/check.svg"); }}

QProgressBar {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 5px; text-align: center; min-height: 20px; }}
QProgressBar::chunk {{ background: {PROGRESS}; border-radius: 4px; }}

QTableWidget {{ gridline-color: {LINE}; }}
QTableWidget::item {{ padding: 4px; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {SELECTED}; color: {TEXT}; }}
QTableWidget QDoubleSpinBox {{ border-radius: 0; border-color: transparent; padding: 0 22px 0 7px;
    background: transparent; }}
QTableWidget QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: 0;
    border-bottom: 1px solid {LINE}; padding: 6px; }}
QTableCornerButton::section {{ background: {PANEL}; border: 0; }}

QTabWidget::pane {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 5px; }}
QTabBar::tab {{ background: {BACK}; color: {MUTED}; padding: 7px 16px; border: 0;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:focus {{ color: {ACCENT}; }}

QMenuBar {{ background: {BACK}; color: {TEXT}; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
QMenuBar::item:selected {{ background: {SELECTED}; }}
QMenu {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {SELECTED}; }}

QSlider::groove:horizontal {{ background: {SELECTED}; height: 5px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 15px; margin: -6px 0;
    border: 1px solid {ACCENT}; border-radius: 7px; }}
QSlider::handle:horizontal:focus {{ border: 2px solid {TEXT}; }}
QSlider:focus {{ border: 1px solid {ACCENT}; border-radius: 4px; }}
QSplitter::handle {{ background: {LINE}; width: 3px; }}
QScrollBar:vertical {{ background: {BACK}; width: 12px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px;
    margin: 2px; }}
QScrollBar:horizontal {{ background: {BACK}; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 30px;
    margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""


def font_family() -> str:
    return "Segoe UI Variable" if QFontDatabase.hasFamily("Segoe UI Variable") else "Segoe UI"


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    font = app.font()
    font.setFamily(font_family())
    app.setFont(font)
    p = QPalette()
    role = QPalette.ColorRole
    for r, color in ((role.Window, BACK), (role.WindowText, TEXT), (role.Base, FIELD),
                     (role.AlternateBase, PANEL), (role.Text, TEXT), (role.Button, FIELD),
                     (role.ButtonText, TEXT), (role.BrightText, BAD), (role.Highlight, ACCENT),
                     (role.HighlightedText, ON_ACCENT), (role.ToolTipBase, FIELD),
                     (role.ToolTipText, TEXT), (role.PlaceholderText, MUTED), (role.Link, ACCENT),
                     (role.Accent, ACCENT)):
        p.setColor(r, QColor(color))
    for r in (role.WindowText, role.Text, role.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, r, QColor(DISABLED))
    app.setPalette(p)
    app.setStyleSheet(SHEET)
    app.setWindowIcon(QIcon(APP_ICON))
