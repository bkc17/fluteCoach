"""Custom-painted widgets: arc tuner and the note highway."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtWidgets import QWidget

from ..feedback.rules import FLAT, HIT, MISSED, SHARP, WRONG
from . import theme
from .lanes import AIR_GOOD, air_fraction, air_in_band

GOOD = QColor(theme.GOOD)
WARN = QColor(theme.WARN)
BAD = QColor(theme.BAD)
GREY = QColor("#7d859c")
VERDICT_COLORS = {HIT: GOOD, SHARP: WARN, FLAT: WARN, WRONG: BAD, MISSED: GREY}


def quality_color(q: Optional[str]) -> QColor:
    return {"good": GOOD, "ok": WARN, "bad": BAD}.get(q or "", QColor("#ffffff"))


def swara_color(semitone: int) -> QColor:
    """One stable colour per scale degree (Sa keeps its colour in every octave)."""
    return QColor.fromHsv(int((semitone % 12) / 12.0 * 300 + 15) % 360, 175, 245)


def _font(base: QFont, px: int, bold: bool = False, weight: Optional[int] = None) -> QFont:
    f = QFont(base)
    f.setPixelSize(px)
    f.setBold(bold)
    if weight is not None:
        f.setWeight(QFont.Weight(weight))
    return f


# ---------------------------------------------------------------- tuner
class TunerWidget(QWidget):
    """Arc tuner: needle shows cents sharp/flat of the nearest note."""

    ZONES = [(-50, -30, "bad"), (-30, -10, "warn"), (-10, 10, "good"), (10, 30, "warn"), (30, 50, "bad")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 270)
        self._name = ""
        self._cents: Optional[float] = None       # latest raw reading
        self._freq: Optional[float] = None
        self._level_db = -120.0
        self._disp = 0.0                          # animated needle position (cents)
        self._alpha = 0.0                         # needle visibility 0..1

    def set_reading(self, name: str, cents: float, freq: float, level_db: float) -> None:
        self._name, self._cents, self._freq, self._level_db = name, cents, freq, level_db

    def clear(self, level_db: float = -120.0) -> None:
        self._name, self._cents, self._freq, self._level_db = "", None, None, level_db

    def tick(self) -> None:
        if self._cents is not None:
            target = max(-60.0, min(60.0, self._cents))
            self._disp += (target - self._disp) * 0.35
            self._alpha += (1.0 - self._alpha) * 0.3
        else:
            self._disp += (0.0 - self._disp) * 0.12
            self._alpha += (0.0 - self._alpha) * 0.15
        self.update()

    @staticmethod
    def _zone_color(kind: str) -> QColor:
        return {"good": GOOD, "warn": WARN, "bad": BAD}[kind]

    def paintEvent(self, _event) -> None:                       # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = max(60.0, min(w * 0.40, h - 140.0))
        cx, cy = w / 2.0, r + 26.0
        rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)

        def ang(c: float) -> float:
            return 90.0 - c / 50.0 * 60.0

        # coloured arc zones; the zone the needle is in lights up
        cur = self._cents
        for c1, c2, kind in self.ZONES:
            col = QColor(self._zone_color(kind))
            lit = cur is not None and c1 <= cur < c2 or (cur is not None and c2 == 50 and cur >= 50) \
                or (cur is not None and c1 == -50 and cur < -50)
            col.setAlpha(255 if lit else 70)
            p.setPen(QPen(col, 12, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(rect, int(ang(c2) * 16), int((ang(c1) - ang(c2)) * 16))
        # end caps and ticks
        p.setPen(QPen(QColor(theme.DIM), 2))
        for c in range(-50, 51, 10):
            a = math.radians(ang(c))
            r1, r2 = r - 22, r - (30 if c % 50 == 0 else 26)
            p.drawLine(QPointF(cx + math.cos(a) * r1, cy - math.sin(a) * r1),
                       QPointF(cx + math.cos(a) * r2, cy - math.sin(a) * r2))
        small = _font(self.font(), 11, True)
        p.setFont(small)
        p.setPen(QColor(theme.MUTED))
        for c, txt in ((-50, "FLAT"), (50, "SHARP")):
            a = math.radians(ang(c))
            p.drawText(QRectF(cx + math.cos(a) * (r + 2) - 32, cy - math.sin(a) * (r + 2) + 6, 64, 18),
                       Qt.AlignCenter, txt)

        # needle
        col = quality_color("good" if cur is not None and abs(cur) <= 10 else
                            "ok" if cur is not None and abs(cur) <= 30 else "bad")
        if self._alpha > 0.02:
            a = math.radians(ang(self._disp))
            tip = QPointF(cx + math.cos(a) * (r - 4), cy - math.sin(a) * (r - 4))
            c = QColor(col)
            c.setAlphaF(self._alpha)
            glow = QColor(c)
            glow.setAlpha(int(60 * self._alpha))
            p.setPen(QPen(glow, 12, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx, cy), tip)
            p.setPen(QPen(c, 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx, cy), tip)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(tip, 7, 7)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.SURFACE3))
        p.drawEllipse(QPointF(cx, cy), 8, 8)

        # note name + numbers
        p.setFont(_font(self.font(), 46, True))
        p.setPen(col if cur is not None else QColor(theme.DIM))
        p.drawText(QRectF(0, cy + 12, w, 58), Qt.AlignHCenter | Qt.AlignVCenter, self._name or "\u2013")
        p.setFont(_font(self.font(), 13))
        p.setPen(QColor(theme.MUTED))
        txt = (f"{self._cents:+.0f} cents   \u00b7   {self._freq:.1f} Hz"
               if cur is not None and self._freq is not None else "play a note")
        p.drawText(QRectF(0, cy + 72, w, 20), Qt.AlignHCenter | Qt.AlignVCenter, txt)

        # air meter (loudness as a proxy for air support), green band = well supported
        frac = air_fraction(self._level_db)
        bar = QRectF(24, h - 14, w - 48, 5)
        lo, hi = air_fraction(AIR_GOOD[0]), air_fraction(AIR_GOOD[1])
        small_b = _font(self.font(), 10, True)
        p.setFont(small_b)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(24, h - 31, 120, 14), Qt.AlignLeft | Qt.AlignVCenter, "AIR")
        p.drawText(QRectF(w - 144, h - 31, 120, 14), Qt.AlignRight | Qt.AlignVCenter,
                   "good" if air_in_band(self._level_db) else "too little" if frac < lo else "too much")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.SURFACE3))
        p.drawRoundedRect(bar, 2.5, 2.5)
        band = QColor(theme.GOOD)
        band.setAlpha(90)
        p.setBrush(band)
        p.drawRoundedRect(QRectF(bar.x() + bar.width() * lo, bar.y(), bar.width() * (hi - lo), bar.height()), 2.5, 2.5)
        g = QLinearGradient(bar.left(), 0, bar.right(), 0)
        g.setColorAt(0.0, QColor(theme.ACCENT2))
        g.setColorAt(1.0, QColor(theme.ACCENT))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(5.0, bar.width() * frac), bar.height()), 2.5, 2.5)
        p.end()


# -------------------------------------------------------------- highway
@dataclass
class LaneInfo:
    base: str        # "Sa", "Re", "C5"
    octave: int      # dots: +1 above, -1 below
    semitone: int
    freq: float


@dataclass
class HwItem:
    lane: Optional[int]        # None = rest
    start: float               # beats from the first note
    beats: float
    label: str


class HighwayWidget(QWidget):
    """Notes fall toward a strike line, Guitar-Hero style. Your live pitch is the
    glowing cursor on the line: put it in the right lane while the note passes."""

    LOOK_AHEAD = 6.0      # beats visible above the strike line
    PAST = 1.6            # beats still drawn below it
    TRAIL_PX_S = 110.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(560, 430)
        self._lanes: List[LaneInfo] = []
        self._items: List[HwItem] = []
        self._verdicts: List[Optional[str]] = []
        self._pos: float = -4.0
        self._count_in = 4.0
        self._active = False
        self._message = ""
        self._cursor_target: Optional[float] = None
        self._cursor_draw: Optional[float] = None
        self._cursor_alpha = 0.0
        self._quality: Optional[str] = None
        self._target_lane: Optional[int] = None
        self._trail: List[tuple] = []
        self._streak = 0
        self._accuracy: Optional[float] = None
        self._flash = 0.0
        self._hold: Optional[tuple] = None      # (slot index, fraction in tune)
        self._restart: set = set()

    def set_hold(self, hold: Optional[tuple]) -> None:
        self._hold = hold

    # ----- data in -----
    def set_exercise(self, lanes: List[LaneInfo], items: List[HwItem], count_in: float = 4.0) -> None:
        self._lanes, self._items = list(lanes), list(items)
        self._verdicts = [None] * len(items)
        # a repeated note starts exactly where the previous note on its lane ends;
        # mark it so it is drawn with a small break and reads as a new note
        self._restart = set()
        last_end = {}
        for idx, it in enumerate(self._items):
            if it.lane is None:
                continue
            if it.lane in last_end and abs(last_end[it.lane] - it.start) < 1e-9:
                self._restart.add(idx)
            last_end[it.lane] = it.start + it.beats
        self._count_in = count_in
        if not self._active:
            self._pos = -count_in
        self.update()

    def set_state(self, active: bool, pos: Optional[float], verdicts: List[Optional[str]],
                  message: str = "", target_lane: Optional[int] = None) -> None:
        self._active = active
        self._pos = pos if pos is not None else -self._count_in
        if verdicts:
            self._verdicts = list(verdicts)
        self._message = message
        self._target_lane = target_lane

    def set_score(self, streak: int, accuracy: Optional[float]) -> None:
        self._streak, self._accuracy = streak, accuracy

    def set_pitch(self, lane_pos: Optional[float], quality: Optional[str] = None) -> None:
        self._cursor_target = lane_pos
        self._quality = quality
        self._trail.append((time.perf_counter(), lane_pos))

    def tick(self) -> None:
        if self._cursor_target is not None:
            if self._cursor_draw is None:
                self._cursor_draw = self._cursor_target
            self._cursor_draw += (self._cursor_target - self._cursor_draw) * 0.4
            self._cursor_alpha += (1.0 - self._cursor_alpha) * 0.4
        else:
            self._cursor_alpha += (0.0 - self._cursor_alpha) * 0.2
        self._flash *= 0.9
        now = time.perf_counter()
        horizon = (self.height() * 0.3) / self.TRAIL_PX_S
        self._trail = [t for t in self._trail if now - t[0] < horizon + 0.2]
        self.update()

    # ----- painting -----
    def paintEvent(self, _event) -> None:                       # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        panel = QPainterPath()
        panel.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 16, 16)
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#141935"))
        bg.setColorAt(1.0, QColor("#0a0d18"))
        p.fillPath(panel, bg)
        p.setClipPath(panel)

        n = len(self._lanes)
        if n == 0:
            p.end()
            return
        left, right, top = 22.0, 22.0, 72.0
        strike_y = max(top + 170.0, h - 150.0)
        lane_w = (w - left - right) / n
        ppb = (strike_y - top) / self.LOOK_AHEAD
        pos = self._pos

        # lane stripes
        for i in range(n):
            if i % 2 == 0:
                p.fillRect(QRectF(left + i * lane_w, top, lane_w, h - top), QColor(255, 255, 255, 7))
        p.setPen(QPen(QColor(255, 255, 255, 14), 1))
        for i in range(n + 1):
            x = left + i * lane_w
            p.drawLine(QPointF(x, top), QPointF(x, h - 10))

        # beat lines (they move with the tabla beat)
        b0, b1 = math.floor(pos - self.PAST), math.ceil(pos + self.LOOK_AHEAD)
        for b in range(b0, b1 + 1):
            y = strike_y - (b - pos) * ppb
            if top - 2 <= y <= strike_y + self.PAST * ppb:
                p.setPen(QPen(QColor(255, 255, 255, 26 if b % 4 else 46), 1))
                p.drawLine(QPointF(left, y), QPointF(w - right, y))

        # notes (clipped at the strike line: they vanish into it)
        verdicts = self._verdicts
        p.save()
        p.setClipRect(QRectF(0, top, w, strike_y - top))
        p.setClipPath(panel, Qt.IntersectClip)
        for idx, it in enumerate(self._items):
            if it.lane is None:
                continue
            end = it.start + it.beats
            if end < pos or it.start > pos + self.LOOK_AHEAD + 0.2:
                continue
            y_bot = strike_y - (it.start - pos) * ppb
            y_top = strike_y - (end - pos) * ppb
            x = left + it.lane * lane_w + 7
            gap = 7.0 if idx in self._restart else 0.0
            rect = QRectF(x, y_top + 1.5, lane_w - 14, max(14.0, y_bot - y_top - 3.0 - gap))
            base = swara_color(self._lanes[it.lane].semitone)
            v = verdicts[idx] if idx < len(verdicts) else None
            col = VERDICT_COLORS[v] if v else base
            active = it.start <= pos < end and self._active
            alpha = 1.0
            if active:                                           # glow
                for grow, a in ((10, 28), (6, 45), (3, 70)):
                    gc = QColor(col)
                    gc.setAlpha(a)
                    p.setPen(Qt.NoPen)
                    p.setBrush(gc)
                    p.drawRoundedRect(rect.adjusted(-grow, -grow, grow, grow), 12 + grow / 2, 12 + grow / 2)
            g = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
            top_c, bot_c = QColor(col).lighter(122), QColor(col).darker(112)
            for c in (top_c, bot_c):
                c.setAlphaF(alpha * (0.95 if v or active else 0.82))
            g.setColorAt(0.0, top_c)
            g.setColorAt(1.0, bot_c)
            p.setBrush(g)
            edge = QColor("#ffffff") if active else QColor(255, 255, 255, 60)
            edge.setAlphaF(min(edge.alphaF(), alpha))
            p.setPen(QPen(edge, 2 if active else 1))
            p.drawRoundedRect(rect, 10, 10)
            if active and self._hold is not None and self._hold[0] == idx:
                frac = max(0.0, min(1.0, self._hold[1]))
                hb = QRectF(rect.left() + 8, rect.top() + 8, rect.width() - 16, 7)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 110))
                p.drawRoundedRect(hb, 3.5, 3.5)
                hc = GOOD if frac >= 0.7 else WARN if frac >= 0.4 else BAD
                p.setBrush(hc)
                p.drawRoundedRect(QRectF(hb.left(), hb.top(), max(4.0, hb.width() * frac), hb.height()), 3.5, 3.5)
            if rect.height() > 24 and alpha > 0.3:
                p.setPen(QColor("#0a0c12"))
                p.setFont(_font(self.font(), 14, True))
                p.drawText(QRectF(rect.left(), rect.bottom() - 26, rect.width(), 22), Qt.AlignCenter, it.label)

        p.restore()

        # fade at the top so notes emerge
        fade = QLinearGradient(0, top, 0, top + 60)
        fade.setColorAt(0.0, QColor("#141935"))
        t0 = QColor("#141935")
        t0.setAlpha(0)
        fade.setColorAt(1.0, t0)
        p.fillRect(QRectF(0, top, w, 60), fade)

        # strike line pulse on every beat
        frac = pos - math.floor(pos)
        pulse = max(0.0, 1.0 - frac * 4.0) if self._active else 0.0
        line = QColor(theme.ACCENT2)
        line.setAlpha(int(90 + 160 * pulse))
        p.setPen(QPen(line, 2.5 + 2.0 * pulse))
        p.drawLine(QPointF(left, strike_y), QPointF(w - right, strike_y))

        # strike pads with swara names
        cur_lane = None if self._cursor_draw is None else int(round(self._cursor_draw))
        flash = {}
        for idx, it in enumerate(self._items):
            v = verdicts[idx] if idx < len(verdicts) else None
            if it.lane is None or not v:
                continue
            age = pos - (it.start + it.beats)
            if 0.0 <= age < 1.4:
                flash[it.lane] = (VERDICT_COLORS[v], 1.0 - age / 1.4)
        for i, ln in enumerate(self._lanes):
            pad = QRectF(left + i * lane_w + 6, strike_y + 12, lane_w - 12, 46)
            c = swara_color(ln.semitone)
            is_target = self._target_lane == i and self._active
            hot = cur_lane == i and self._cursor_alpha > 0.3
            fillc = QColor(c)
            fillc.setAlpha(120 if is_target else 70 if hot else 36)
            p.setBrush(fillc)
            border = QColor(c)
            border.setAlpha(255 if is_target else 190 if hot else 90)
            p.setPen(QPen(border, 2 if (is_target or hot) else 1))
            p.drawRoundedRect(pad, 12, 12)
            if i in flash:
                fc, fa = flash[i]
                fcol = QColor(fc)
                fcol.setAlphaF(0.85 * fa)
                p.setPen(Qt.NoPen)
                p.setBrush(fcol)
                p.drawRoundedRect(pad, 12, 12)
            p.setPen(QColor(theme.TEXT) if (is_target or hot or i in flash) else QColor(theme.MUTED))
            p.setFont(_font(self.font(), 15, True))
            p.drawText(pad, Qt.AlignCenter, self._pretty(ln.base))
            if ln.octave:                                          # octave dots (Indian notation)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.TEXT if (is_target or hot) else theme.MUTED))
                for k in range(abs(ln.octave)):
                    dy = pad.top() + 7 - k * 6 if ln.octave > 0 else pad.bottom() - 7 + k * 6
                    p.drawEllipse(QPointF(pad.center().x(), dy), 2.2, 2.2)

        # pitch trail (below the line) and cursor
        now = time.perf_counter()
        prev = None
        for t, lp in self._trail:
            if lp is None:
                prev = None
                continue
            lp = max(-0.45, min(n - 0.55, lp))
            pt = QPointF(left + (lp + 0.5) * lane_w, strike_y + 70 + (now - t) * self.TRAIL_PX_S)
            if prev is not None and pt.y() < h - 8:
                age = min(1.0, (now - t) * self.TRAIL_PX_S / (h - strike_y - 80))
                c = quality_color(self._quality)
                c.setAlphaF(max(0.0, 0.7 * (1.0 - age)))
                p.setPen(QPen(c, 3, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(prev, pt)
            prev = pt
        if self._active and self._target_lane is not None:
            tx = left + (self._target_lane + 0.5) * lane_w
            ring = QColor("#ffffff")
            ring.setAlpha(150)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(ring, 2, Qt.DashLine))
            p.drawEllipse(QPointF(tx, strike_y), 20, 20)
        if self._cursor_draw is not None and self._cursor_alpha > 0.03:
            lp = max(-0.45, min(n - 0.55, self._cursor_draw))
            cpt = QPointF(left + (lp + 0.5) * lane_w, strike_y)
            col = quality_color(self._quality)
            rg = QRadialGradient(cpt, 30)
            gcol = QColor(col)
            gcol.setAlphaF(0.55 * self._cursor_alpha)
            rg.setColorAt(0.0, gcol)
            gcol2 = QColor(col)
            gcol2.setAlpha(0)
            rg.setColorAt(1.0, gcol2)
            p.setPen(Qt.NoPen)
            p.setBrush(rg)
            p.drawEllipse(cpt, 30, 30)
            core = QColor(col)
            core.setAlphaF(self._cursor_alpha)
            p.setBrush(core)
            p.setPen(QPen(QColor(255, 255, 255, int(220 * self._cursor_alpha)), 2))
            p.drawEllipse(cpt, 9, 9)

        # header: streak, message, accuracy
        p.setPen(QColor(theme.MUTED))
        p.setFont(_font(self.font(), 11, True))
        p.drawText(QRectF(24, 14, 120, 16), Qt.AlignLeft, "STREAK")
        p.drawText(QRectF(w - 144, 14, 120, 16), Qt.AlignRight, "ACCURACY")
        p.setPen(QColor(theme.TEXT))
        p.setFont(_font(self.font(), 26, True))
        p.drawText(QRectF(24, 28, 120, 34), Qt.AlignLeft | Qt.AlignVCenter, str(self._streak))
        acc = "\u2013" if self._accuracy is None else f"{self._accuracy:.0f}%"
        p.drawText(QRectF(w - 144, 28, 120, 34), Qt.AlignRight | Qt.AlignVCenter, acc)
        p.setFont(_font(self.font(), 14, True))
        p.setPen(QColor(theme.TEXT))
        msg = self._message or ("Press Start to begin" if not self._active else "")
        p.drawText(QRectF(150, 22, w - 300, 40), Qt.AlignCenter, msg)

        # big count-in number
        if self._active and pos < 0:
            num = int(math.ceil(-pos))
            f2 = (-pos) % 1.0
            c = QColor(theme.TEXT)
            c.setAlpha(int(120 + 100 * (1.0 - f2)))
            p.setPen(c)
            p.setFont(_font(self.font(), int(84 + 30 * (1.0 - f2)), True))
            p.drawText(QRectF(0, top + 20, w, (strike_y - top) * 0.6), Qt.AlignCenter, str(num))
        p.end()

    @staticmethod
    def _pretty(base: str) -> str:
        from .lanes import pretty_swara
        return pretty_swara(base)
