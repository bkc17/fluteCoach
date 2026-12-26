"""Deterministic pitch detection: the YIN algorithm in pure numpy.

Reference: de Cheveigne & Kawahara (2002), "YIN, a fundamental frequency
estimator for speech and music".  No machine learning, no randomness: the same
samples always give the same answer.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class PitchResult:
    freq: Optional[float]   # Hz, or None if no reliable pitch
    clarity: float          # 0..1, higher = cleaner periodic tone


def rms_dbfs(x) -> float:
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return -120.0
    rms = math.sqrt(float(np.mean(x * x)))
    return 20.0 * math.log10(max(rms, 1e-6))


def _next_pow2(n: int) -> int:
    p = 1
    while p < n:
        p <<= 1
    return p


class YinPitchDetector:
    def __init__(self, sample_rate: float, fmin: float = 120.0, fmax: float = 2300.0,
                 threshold: float = 0.15, max_aperiodicity: float = 0.35,
                 min_level_db: float = -70.0):
        if not 20.0 <= fmin < fmax:
            raise ValueError("need 20 <= fmin < fmax")
        self.sr = float(sample_rate)
        self.threshold = float(threshold)
        self.max_aperiodicity = float(max_aperiodicity)
        self.min_level_db = float(min_level_db)
        self.tau_min = max(2, int(self.sr / fmax))
        self.tau_max = int(math.ceil(self.sr / fmin)) + 1
        self.window = max(1024, 2 * self.tau_max)
        self.frame_size = self.window + self.tau_max     # samples needed per call
        self._nfft = _next_pow2(self.frame_size)
        if self.tau_min >= self.tau_max - 2:
            raise ValueError("sample rate too low for this frequency range")

    def _difference(self, x: np.ndarray) -> np.ndarray:
        W, tmax = self.window, self.tau_max
        a = np.fft.rfft(x[:W], self._nfft)
        b = np.fft.rfft(x, self._nfft)
        r = np.fft.irfft(np.conj(a) * b, self._nfft)[: tmax + 1]
        cs = np.concatenate(([0.0], np.cumsum(x * x)))
        tau = np.arange(tmax + 1)
        d = cs[W] + (cs[W + tau] - cs[tau]) - 2.0 * r
        d[0] = 0.0
        np.maximum(d, 0.0, out=d)
        return d

    @staticmethod
    def _cmnd(d: np.ndarray) -> np.ndarray:
        cm = np.ones_like(d)
        csum = np.cumsum(d[1:])
        tau = np.arange(1, d.shape[0], dtype=np.float64)
        cm[1:] = np.where(csum > 0.0, d[1:] * tau / np.maximum(csum, 1e-30), 1.0)
        return cm

    def detect(self, samples) -> PitchResult:
        x = np.asarray(samples, dtype=np.float64)
        if x.shape[0] < self.frame_size:
            raise ValueError(f"need at least {self.frame_size} samples")
        x = x[-self.frame_size:]
        if not np.all(np.isfinite(x)):
            return PitchResult(None, 0.0)
        x = x - x.mean()
        if rms_dbfs(x) < self.min_level_db:
            return PitchResult(None, 0.0)
        cm = self._cmnd(self._difference(x))
        lo, hi = self.tau_min, self.tau_max - 1      # search lo .. hi-1
        seg = cm[lo:hi]
        # Take the first dip under the threshold. If the signal is noisy and no
        # dip is that low, accept the first dip that is nearly as good as the
        # best one (this stops octave-down errors on breathy notes).
        gmin = float(seg.min())
        limit = max(self.threshold, gmin + 0.10)
        below = np.nonzero(seg < limit)[0]
        t = lo + (int(below[0]) if below.size else int(np.argmin(seg)))
        while t + 1 < hi and cm[t + 1] < cm[t]:
            t += 1
        t = min(max(t, lo), hi - 1)
        s0, s1, s2 = cm[t - 1], cm[t], cm[t + 1]
        den = s0 - 2.0 * s1 + s2
        shift = 0.5 * (s0 - s2) / den if abs(den) > 1e-12 else 0.0
        shift = max(-1.0, min(1.0, shift))
        tau_f = t + shift
        clarity = float(min(1.0, max(0.0, 1.0 - cm[t])))
        if cm[t] > self.max_aperiodicity or tau_f <= 0:
            return PitchResult(None, clarity)
        return PitchResult(self.sr / tau_f, clarity)
