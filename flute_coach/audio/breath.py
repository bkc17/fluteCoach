"""Turn a run of analysis frames (one held note) into plain numbers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np

from .types import Frame


@dataclass(frozen=True)
class NoteStats:
    n_frames: int
    n_voiced: int
    voiced_ratio: float
    median_cents: Optional[float]      # versus the target pitch
    median_freq: Optional[float]
    wobble_cents: Optional[float]      # robust spread around the trend (vibrato/shake)
    level_db_median: Optional[float]
    level_slope_db_s: Optional[float]  # dB per second (negative = fading)
    cents_slope_s: Optional[float]     # cents per second
    clarity_mean: Optional[float]


def _linfit(ts: np.ndarray, ys: np.ndarray):
    """Least-squares line. Returns (slope, fitted) or None if not enough data."""
    if ts.size < 5 or (ts.max() - ts.min()) < 0.25:
        return None
    tc = ts - ts.mean()
    denom = float(np.dot(tc, tc))
    if denom <= 0.0:
        return None
    slope = float(np.dot(tc, ys - ys.mean()) / denom)
    fitted = ys.mean() + slope * tc
    return slope, fitted


def summarize(frames: Sequence[Frame], target_hz: float, min_clarity: float = 0.5) -> NoteStats:
    n = len(frames)
    if n == 0:
        return NoteStats(0, 0, 0.0, None, None, None, None, None, None, None)
    level_med = float(np.median([f.level_db for f in frames]))
    voiced: List[Frame] = [f for f in frames if f.freq is not None and f.clarity >= min_clarity]
    if not voiced:
        return NoteStats(n, 0, 0.0, None, None, None, level_med, None, None, None)

    freqs = np.array([f.freq for f in voiced], dtype=np.float64)
    cents = 1200.0 * np.log2(freqs / target_hz)
    ts = np.array([f.t for f in voiced], dtype=np.float64)
    lv = np.array([f.level_db for f in voiced], dtype=np.float64)
    med = float(np.median(cents))

    fit_c = _linfit(ts, cents)
    if fit_c is not None:
        cents_slope, fitted = fit_c
        resid = cents - fitted
    else:
        cents_slope, resid = None, cents - med
    wobble = float(1.4826 * np.median(np.abs(resid - np.median(resid))))

    fit_l = _linfit(ts, lv)
    level_slope = fit_l[0] if fit_l is not None else None

    return NoteStats(
        n_frames=n,
        n_voiced=len(voiced),
        voiced_ratio=len(voiced) / n,
        median_cents=med,
        median_freq=float(target_hz * 2.0 ** (med / 1200.0)),
        wobble_cents=wobble,
        level_db_median=level_med,
        level_slope_db_s=level_slope,
        cents_slope_s=cents_slope,
        clarity_mean=float(np.mean([f.clarity for f in voiced])),
    )
