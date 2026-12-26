"""Tabla bols (from real recordings) and taals.

The strokes are public-domain recordings in the samples/ folder.
"""
from __future__ import annotations

import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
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


SAMPLES = Path(__file__).parent / "samples"
# Pitch of the recorded treble drum (dayan): its harmonics sit at 2x, 3x, 4x this.
DAYAN_HZ = 279.5
_PITCHED = {"na", "tin", "tas", "tun"}                 # retuned to the player's Sa
_LEVEL = {"na": 0.42, "tin": 0.42, "tas": 0.40, "tun": 0.42, "te": 0.36, "re": 0.36,
          "ge": 0.50, "ke": 0.28}
# bol -> the recorded strokes played together
_BOLS = {
    "na": ("na",), "ta": ("na",), "tin": ("tin",), "tun": ("tun",),
    "te": ("te",), "ti": ("te",), "re": ("re",), "ge": ("ge",), "ke": ("ke",),
    "dha": ("na", "ge"), "dhin": ("tin", "ge"), "dhi": ("tas", "ge"),
}


@lru_cache(maxsize=None)
def _load(name: str) -> Tuple[np.ndarray, int]:
    with wave.open(str(SAMPLES / f"{name}.wav"), "rb") as f:
        sr = f.getframerate()
        data = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
    return data.astype(np.float64) / 32768.0, sr


def dayan_target(tonic_hz: float) -> float:
    """Sa moved by octaves to within half an octave of the recorded drum."""
    f = float(tonic_hz)
    while f > DAYAN_HZ * 2 ** 0.5:
        f /= 2.0
    while f < DAYAN_HZ / 2 ** 0.5:
        f *= 2.0
    return f


class BolBank:
    """Tabla bols made from recordings of a real tabla (see samples/CREDITS.txt)."""

    def __init__(self, sample_rate: float, tonic_hz: float):
        self.sr = float(sample_rate)
        self.f0 = dayan_target(tonic_hz)
        self._cache: Dict[str, np.ndarray] = {}

    def _stroke(self, name: str) -> np.ndarray:
        x, sr = _load(name)
        speed = self.f0 / DAYAN_HZ if name in _PITCHED else 1.0
        step = speed * sr / self.sr
        pos = np.arange(0.0, x.size - 1, step)
        y = np.interp(pos, np.arange(x.size), x)
        return y * _LEVEL[name]

    def get(self, bol: str) -> np.ndarray:
        if bol in self._cache:
            return self._cache[bol]
        if bol == "tita":                      # preview; render_cycle places the halves by tempo
            gap = np.zeros(int(0.12 * self.sr))
            parts = [self.get("te"), np.concatenate((gap, self.get("re")))]
        elif bol in _BOLS:
            parts = [self._stroke(n) for n in _BOLS[bol]]
        else:
            raise ValueError(f"unknown bol {bol!r}")
        w = np.zeros(max(p.size for p in parts))
        for p in parts:
            w[: p.size] += p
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
        if bol == "tita":                       # two even strokes, half a beat each
            _add_wrapped(out, bank.get("te") * gain, int(round(i * spb)))
            _add_wrapped(out, bank.get("re") * gain, int(round((i + 0.5) * spb)))
            continue
        _add_wrapped(out, bank.get(bol) * gain, int(round(i * spb)))
    peak = float(np.max(np.abs(out)))
    if peak > 0.9:
        out *= 0.9 / peak
    return out.astype(np.float32)
