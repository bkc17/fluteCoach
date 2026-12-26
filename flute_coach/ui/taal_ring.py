"""Tala circle: one point per beat, clock-style, lit in time with the tabla."""
from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..tabla.synth import DEFAULT_TAAL, TAALS
from . import theme
from .widgets import _font


def beat_index(beat: Optional[float], cycle: int) -> Optional[int]:
    """0-based beat within the cycle, or None before the tabla is audible."""
    if beat is None or beat < 0:
        return None
    return int(math.floor(beat)) % cycle


class TaalRingWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(560, 430)
        self._taal = TAALS[DEFAULT_TAAL]
        self._beat: Optional[float] = None       # None = tabla stopped
        self._message = ""

    def set_state(self, taal_name: str, beat: Optional[float], message: str = "") -> None:
        self._taal, self._beat, self._message = TAALS[taal_name], beat, message
        self.update()

    @property
    def index(self) -> Optional[int]:
        return beat_index(self._beat, len(self._taal.bols))

    def point_position(self, i: int) -> QPointF:
        """Centre of point i. Point 0 is at 12 o'clock; the rest run clockwise."""
        n = len(self._taal.bols)
        r = max(60.0, min(self.width(), self.height()) / 2.0 - 46.0)
        a = 2 * math.pi * i / n
        return QPointF(self.width() / 2.0 + r * math.sin(a), self.height() / 2.0 - r * math.cos(a))

    def paintEvent(self, _event) -> None:                   # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        panel = QPainterPath()
        panel.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 16, 16)
        p.fillPath(panel, QColor("#10142a"))

        bols = self._taal.bols
        n = len(bols)
        cur = self.index
        starts, total = [], 0                       # first beat of each vibhag
        for length in self._taal.grouping:
            starts.append(total)
            total += length

        centre = QPointF(w / 2.0, h / 2.0)
        r = max(60.0, min(w, h) / 2.0 - 46.0)
        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centre, r, r)

        dot = max(17.0, min(27.0, math.pi * r / n * 0.8))
        for i, bol in enumerate(bols):
            pt = self.point_position(i)
            lit = i == cur
            base = QColor(theme.ACCENT if i == 0 else theme.ACCENT2)
            if lit:
                glow = QRadialGradient(pt, dot * 2.3)
                c0, c1 = QColor(base), QColor(base)
                c0.setAlpha(190)
                c1.setAlpha(0)
                glow.setColorAt(0.0, c0)
                glow.setColorAt(1.0, c1)
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(pt, dot * 2.3, dot * 2.3)
            p.setBrush(base if lit else QColor(theme.SURFACE2))
            edge = base if i in starts else QColor(theme.BORDER)
            p.setPen(QPen(QColor("#ffffff") if lit else edge, 3 if lit else 2))
            p.drawEllipse(pt, dot, dot)
            p.setPen(QColor("#0a0c12") if lit else QColor(theme.TEXT))
            p.setFont(_font(self.font(), 13, True))
            p.drawText(QRectF(pt.x() - dot, pt.y() - dot + 4, 2 * dot, dot), Qt.AlignCenter, bol.capitalize())
            p.setFont(_font(self.font(), 10, True))
            p.setPen(QColor("#0a0c12") if lit else QColor(theme.MUTED))
            p.drawText(QRectF(pt.x() - dot, pt.y() + 1, 2 * dot, dot - 5), Qt.AlignCenter, str(i + 1))

        # centre: beat number, bol, and what to play
        p.setPen(QColor(theme.TEXT) if cur is not None else QColor(theme.DIM))
        p.setFont(_font(self.font(), 64, True))
        p.drawText(QRectF(0, h / 2 - 76, w, 76), Qt.AlignCenter, str(cur + 1) if cur is not None else "\u2013")
        p.setFont(_font(self.font(), 22, True))
        p.drawText(QRectF(0, h / 2 + 2, w, 30), Qt.AlignCenter,
                   bols[cur].capitalize() if cur is not None else "")
        p.setPen(QColor(theme.MUTED))
        p.setFont(_font(self.font(), 14, True))
        text = self._message or ("Press Play tabla to start" if self._beat is None else "")
        p.drawText(QRectF(0, h / 2 + 38, w, 24), Qt.AlignCenter, text)
        p.end()
