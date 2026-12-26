"""Dark theme: colour tokens, application palette and the style sheet."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette

BG = "#0b0d14"
SURFACE = "#141824"
SURFACE2 = "#1b2132"
SURFACE3 = "#252c42"
BORDER = "#283048"
TEXT = "#e8ebf4"
MUTED = "#8b93ab"
DIM = "#586079"
ACCENT = "#8b6bff"
ACCENT2 = "#2fd8c8"
GOOD = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"

FONT_FAMILIES = ["Inter", "SF Pro Text", "Segoe UI", "Helvetica Neue", "Roboto", "Noto Sans", "Arial"]

QSS = f"""
* {{ font-size: 13px; color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {SURFACE3}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}

QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 16px; }}
QLabel#cardTitle {{ color: {MUTED}; font-size: 11px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#appTitle {{ font-size: 22px; font-weight: 800; }}
QLabel#appSub {{ color: {MUTED}; font-size: 12px; }}
QLabel#bpm {{ font-size: 30px; font-weight: 800; }}
QLabel#bpmUnit {{ color: {MUTED}; font-size: 11px; font-weight: 700; }}

QPushButton {{
    background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 9px 14px; font-weight: 600;
}}
QPushButton:hover {{ background: {SURFACE3}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: {DIM}; background: #111522; border-color: #1c2234; }}
QPushButton:checked {{ background: #2a2f55; border: 1px solid {ACCENT}; }}
QPushButton#primary {{
    border: none; color: #0a0c12; font-size: 14px; font-weight: 800; padding: 12px 18px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2});
}}
QPushButton#primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9d82ff, stop:1 #52e6d8);
}}
QPushButton#primary:disabled {{ background: #1b2033; color: {DIM}; }}
QPushButton#stop {{ background: #2a1a24; border: 1px solid #5a2a3a; color: #ffb4b4; }}
QPushButton#stop:hover {{ background: #3a2030; }}
QPushButton#stop:disabled {{ background: #111522; color: {DIM}; border-color: #1c2234; }}

QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 7px 10px; selection-background-color: {ACCENT};
}}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{ border-color: #3a4468; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color: {DIM}; background: #111522; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE2}; border: 1px solid {BORDER}; outline: 0;
    selection-background-color: {SURFACE3}; padding: 4px;
}}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}

QSlider::groove:horizontal {{ height: 6px; background: {SURFACE3}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{
    border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2});
}}
QSlider::handle:horizontal {{ background: #ffffff; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; }}
QSlider::handle:horizontal:hover {{ background: #dcd6ff; }}
QSlider:disabled {{ }}

QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{ width: 38px; height: 20px; border-radius: 10px; background: {SURFACE3}; border: 1px solid {BORDER}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: {SURFACE}; width: 14px; margin: 4px 2px; border-radius: 7px; }}
QScrollBar::handle:vertical {{ background: #3a4468; border-radius: 6px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QPlainTextEdit, QTextBrowser {{ background: transparent; border: none; selection-background-color: {ACCENT}; }}
QLabel#pill {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 12px; padding: 4px 12px; color: {MUTED}; font-weight: 600; }}
QLabel#pillOn {{ background: #12302c; border: 1px solid #1f5f55; border-radius: 12px; padding: 4px 12px; color: {GOOD}; font-weight: 600; }}
"""


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(BG))
    pal.setColor(QPalette.WindowText, QColor(TEXT))
    pal.setColor(QPalette.Base, QColor(SURFACE2))
    pal.setColor(QPalette.AlternateBase, QColor(SURFACE))
    pal.setColor(QPalette.Text, QColor(TEXT))
    pal.setColor(QPalette.Button, QColor(SURFACE2))
    pal.setColor(QPalette.ButtonText, QColor(TEXT))
    pal.setColor(QPalette.ToolTipBase, QColor(SURFACE3))
    pal.setColor(QPalette.ToolTipText, QColor(TEXT))
    pal.setColor(QPalette.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("#0a0c12"))
    pal.setColor(QPalette.PlaceholderText, QColor(DIM))
    app.setPalette(pal)
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(QSS)
