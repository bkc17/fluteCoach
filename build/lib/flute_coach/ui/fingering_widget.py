"""Animated bansuri diagram: holes open and close as the note changes."""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..fingering.bansuri import HOLES, describe, hole_states
from . import theme
from .widgets import _font

SKIN = QColor("#d9a57a")


class FingeringWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(340, 190)
        self._name = ""
        self._swara: Optional[str] = None
        self._mouth_right = False
        self._targets: List[float] = [0.0] * HOLES        # 0 = closed, 1 = open
        self._shown: List[float] = [0.0] * HOLES          # animated

    def set_note(self, name: str, swara: Optional[str]) -> None:
        """name: what to show in the title (e.g. "Sa'"); swara: the lower-octave sargam
        base used to look up the holes, or None when there is no picture for it."""
        if (name, swara) == (self._name, self._swara):
            return
        self._name, self._swara = name, swara
        states = hole_states(swara)
        if states is not None:                             # no picture: keep the last one
            self._targets = [1.0 if s else 0.0 for s in states]
        self.update()

    def set_mouth_right(self, on: bool) -> None:
        self._mouth_right = bool(on)
        self.update()

    @property
    def swara(self) -> Optional[str]:
        return self._swara

    @property
    def name(self) -> str:
        return self._name

    def tick(self) -> None:
        moved = False
        for i in range(HOLES):
            d = self._targets[i] - self._shown[i]
            if abs(d) > 1e-3:
                self._shown[i] += d * 0.3
                moved = True
            else:
                self._shown[i] = self._targets[i]
        if moved or self.isVisible():
            self.update()

    def _title_text(self) -> str:
        return self._name if self._name else "\u2013"

    def _caption(self) -> str:
        if not self._name:
            return "Play a note to see its finger position."
        if self._swara is None:
            return "No picture for this note yet (upper octave or half-hole)."
        return describe(self._swara)

    def paintEvent(self, _event) -> None:                  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mouth_left = not self._mouth_right

        # title line
        p.setPen(QColor(theme.TEXT))
        p.setFont(_font(self.font(), 22, True))
        p.drawText(QRectF(16, 6, w - 32, 32), Qt.AlignLeft | Qt.AlignVCenter,
                   self._title_text())
        p.setFont(_font(self.font(), 12))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(16, 36, w - 32, 18), Qt.AlignLeft | Qt.AlignVCenter, self._caption())

        # tube
        x0, x1 = 44.0, w - 44.0
        if not mouth_left:
            x0, x1 = x1, x0
        cy = h * 0.58
        r = 16.0
        tube = QRectF(min(x0, x1), cy - r, abs(x1 - x0), 2 * r)
        g = QLinearGradient(tube.left(), tube.top(), tube.left(), tube.bottom())
        g.setColorAt(0.0, QColor("#2c3450"))
        g.setColorAt(1.0, QColor("#161b2c"))
        p.setPen(QPen(QColor(theme.BORDER), 1.5))
        p.setBrush(g)
        p.drawRoundedRect(tube, r, r)

        def x_of(hole: int) -> float:                       # hole 1..6 from the mouth-piece
            t = (hole) / (HOLES + 1)
            return x0 + (x1 - x0) * t

        # blow hole (mouth-piece end)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.BG))
        p.drawEllipse(QPointF(x0 + (-10 if mouth_left else 10), cy), 7, 9)

        for i in range(HOLES):
            hx = x_of(i + 1)
            o = self._shown[i]                              # 0 closed .. 1 open
            p.setPen(QPen(QColor(theme.BORDER), 1))
            p.setBrush(QColor(theme.BG))
            p.drawEllipse(QPointF(hx, cy), 8.5, 8.5)
            if o < 0.999:
                # finger pad covers the hole; it lifts as the hole opens
                pad = QColor(SKIN)
                pad.setAlphaF(1.0 - o)
                p.setPen(Qt.NoPen)
                p.setBrush(pad)
                p.drawEllipse(QPointF(hx, cy - 6 * o), 11, 11)
            if o > 0.001:
                glow = QRadialGradient(QPointF(hx, cy), 14)
                c = QColor(theme.ACCENT2)
                c.setAlphaF(0.6 * o)
                glow.setColorAt(0.0, c)
                c2 = QColor(theme.ACCENT2)
                c2.setAlpha(0)
                glow.setColorAt(1.0, c2)
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(hx, cy), 14, 14)
            p.setPen(QColor(theme.MUTED))
            p.setFont(_font(self.font(), 11, True))
            p.drawText(QRectF(hx - 12, cy + 26, 24, 16), Qt.AlignCenter, str(i + 1))
        p.setPen(QColor(theme.DIM))
        p.setFont(_font(self.font(), 10))
        p.drawText(QRectF(16, h - 20, w - 32, 16), Qt.AlignCenter,
                   "Covered = Pa convention. Check with your teacher.")
        p.end()
