"""Small data types shared by the audio and scoring code."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Frame:
    """One analysis result (about every 20 ms)."""
    t: float                 # time in seconds (time.perf_counter timeline)
    beat: Optional[float]    # latency-compensated beat position, None if no clock
    freq: Optional[float]    # Hz, None when no clear pitch
    clarity: float           # 0..1 (1 = perfectly periodic / clean tone)
    level_db: float          # RMS level in dBFS
