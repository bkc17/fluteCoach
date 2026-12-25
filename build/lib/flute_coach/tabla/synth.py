"""Synthesised tabla bols (so the app works with no sample files) and taals.

The sounds are approximations built from decaying harmonic partials (dayan,
the treble drum) and a pitch-bending sine (bayan, the bass drum). They are
fully deterministic (fixed noise seed).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np


@dataclass(frozen=True)
class Taal:
    name: str
    bols: Tuple[str, ...]            # one bol per beat; "-" = silence
    grouping: Tuple[int, ...]        # vibhag lengths, for display only


TAALS: Dict[str, Taal] = {
    "Teental (16 beats)": Taal(
        "Teental (16 beats)",
        ("dha", "dhin", "dhin", "dha", "dha", "dhin", "dhin", "dha",
         "dha", "tin", "tin", "ta", "tita", "dhin", "dhin", "dha"),
        (4, 4, 4, 4)),
    "Keherwa (8 beats)": Taal(
        "Keherwa (8 beats)",
        ("dha", "ge", "na", "ti", "na", "ke", "dhi", "na"),
        (4, 4)),
    "Dadra (6 beats)": Taal(
        "Dadra (6 beats)",
        ("dha", "dhi", "na", "dha", "ti", "na"),
        (3, 3)),
    "Rupak (7 beats)": Taal(
        "Rupak (7 beats)",
        ("tin", "tin", "na", "dhi", "na", "dhi", "na"),
        (3, 2, 2)),
    "Jhaptal (10 beats)": Taal(
        "Jhaptal (10 beats)",
        ("dhi", "na", "dhi", "dhi", "na", "ti", "na", "dhi", "dhi", "na"),
        (2, 3, 2, 3)),
}
DEFAULT_TAAL = "Teental (16 beats)"


def fold_tonic(hz: float) -> float:
    """Bring the tonic into a comfortable range for the dayan (110-220 Hz)."""
    f = float(hz)
    while f > 220.0:
        f /= 2.0
    while f < 110.0:
        f *= 2.0
    return f


class BolBank:
    def __init__(self, sample_rate: float, tonic_hz: float):
        self.sr = float(sample_rate)
        self.f0 = fold_tonic(tonic_hz)
        self._cache: Dict[str, np.ndarray] = {}

    # ----- helpers -----
    def _t(self, dur: float) -> np.ndarray:
        return np.arange(int(dur * self.sr)) / self.sr

    def _noise(self, n: int, seed: int) -> np.ndarray:
        return np.random.default_rng(seed).standard_normal(n)

    def _finish(self, x: np.ndarray, peak: float) -> np.ndarray:
        fade = max(1, int(0.004 * self.sr))
        x = x.copy()
        x[-fade:] *= np.linspace(1.0, 0.0, fade)
        m = float(np.max(np.abs(x)))
        return (x * (peak / m)).astype(np.float64) if m > 0 else x

    def _dayan(self, tau: float, dur: float, partials, seed: int) -> np.ndarray:
        t = self._t(dur)
        sig = np.zeros_like(t)
        for k, a in enumerate(partials, start=1):
            sig += a * np.sin(2 * np.pi * self.f0 * k * t) * np.exp(-t / (tau / (1 + 0.35 * (k - 1))))
        sig *= 1.0 - np.exp(-t / 0.0006)
        click = self._noise(t.size, seed) * np.exp(-t / 0.003) * 0.25
        return self._finish(sig + click, 0.45)

    def _ge(self) -> np.ndarray:
        fb = self.f0 / 2.0
        while fb < 70.0:
            fb *= 2.0
        t = self._t(0.55)
        inst = fb * (1.0 + 0.45 * np.exp(-t / 0.05))
        phase = 2 * np.pi * np.cumsum(inst) / self.sr
        sig = np.sin(phase) * np.exp(-t / 0.18) * (1.0 - np.exp(-t / 0.001))
        return self._finish(sig, 0.55)

    def _ke(self) -> np.ndarray:
        t = self._t(0.06)
        n = self._noise(t.size, 7)
        kernel = np.ones(8) / 8.0
        n = np.convolve(n, kernel, mode="same")
        return self._finish(n * np.exp(-t / 0.012), 0.3)

    @staticmethod
    def _mix(*parts: np.ndarray) -> np.ndarray:
        n = max(p.size for p in parts)
        out = np.zeros(n)
        for p in parts:
            out[: p.size] += p
        return out

    # ----- public -----
    def get(self, bol: str) -> np.ndarray:
        if bol in self._cache:
            return self._cache[bol]
        if bol == "na" or bol == "ta":
            w = self._dayan(0.07, 0.25, (1.0, 0.5, 0.35, 0.2, 0.12), 1)
        elif bol == "ti":
            w = self._dayan(0.04, 0.15, (1.0, 0.45, 0.3, 0.15), 2)
        elif bol == "tin":
            w = self._dayan(0.25, 0.7, (1.0, 0.55, 0.3, 0.15), 3)
        elif bol == "tun":
            w = self._dayan(0.40, 0.9, (1.0, 0.25), 4)
        elif bol == "ge":
            w = self._ge()
        elif bol == "ke":
            w = self._ke()
        elif bol == "tita":
            ti, ta = self.get("ti"), self.get("ta")
            gap = np.zeros(int(0.09 * self.sr))
            w = self._mix(ti, np.concatenate((gap, ta)))
        elif bol == "dha":
            w = self._mix(self.get("na"), self.get("ge"))
        elif bol == "dhin":
            w = self._mix(self.get("tin"), self.get("ge"))
        elif bol == "dhi":
            w = self._mix(self._dayan(0.12, 0.35, (1.0, 0.5, 0.25), 5), self.get("ge"))
        else:
            raise ValueError(f"unknown bol {bol!r}")
        w = np.asarray(w, dtype=np.float64)
        self._cache[bol] = w
        return w


def _add_wrapped(out: np.ndarray, w: np.ndarray, start: int) -> None:
    n = out.shape[0]
    start %= n
    first = min(w.shape[0], n - start)
    out[start:start + first] += w[:first]
    rest = w[first:]
    while rest.shape[0] > 0:        # tail wraps round to the start of the cycle
        m = min(rest.shape[0], n)
        out[:m] += rest[:m]
        rest = rest[m:]


def render_cycle(taal: Taal, bank: BolBank, bpm: float) -> np.ndarray:
    """One full cycle of the taal at `bpm`, as float32 in [-0.9, 0.9]."""
    if not 20.0 <= bpm <= 400.0:
        raise ValueError("bpm out of range")
    spb = bank.sr * 60.0 / bpm
    n = int(round(spb * len(taal.bols)))
    out = np.zeros(n, dtype=np.float64)
    for i, bol in enumerate(taal.bols):
        if bol == "-":
            continue
        gain = 1.25 if i == 0 else 1.0          # accent the sam
        _add_wrapped(out, bank.get(bol) * gain, int(round(i * spb)))
    peak = float(np.max(np.abs(out)))
    if peak > 0.9:
        out *= 0.9 / peak
    return out.astype(np.float32)
