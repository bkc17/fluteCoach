"""Small layout helpers shared by the main window and the settings dialog."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


def make_card(title: str = ""):
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 16)
    lay.setSpacing(10)
    if title:
        lab = QLabel(title.upper())
        lab.setObjectName("cardTitle")
        lay.addWidget(lab)
    return frame, lay


def labelled(text: str, widget: QWidget) -> QWidget:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    lab = QLabel(text)
    lab.setObjectName("muted")
    v.addWidget(lab)
    v.addWidget(widget)
    return box
