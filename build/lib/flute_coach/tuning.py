"""Note naming, tuning systems and cents maths.

Pure functions only: no audio, no GUI. Everything here is deterministic.

Two modes:
  * "western": equal temperament, notes named C4, A#4, ...
  * "sargam":  Hindustani note names relative to a chosen Sa, using 5-limit
               just intonation targets (how a bansuri is normally tuned).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

WESTERN = "western"
SARGAM = "sargam"

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# lower case = komal (flat) ; "MA" = tivra Ma (sharp 4th)
SARGAM_NAMES = ["Sa", "re", "Re", "ga", "Ga", "Ma", "MA", "Pa", "dha", "Dha", "ni", "Ni"]
JUST_RATIOS = [1.0, 16 / 15, 9 / 8, 6 / 5, 5 / 4, 4 / 3, 45 / 32, 3 / 2, 8 / 5, 5 / 3, 9 / 5, 15 / 8]

_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_to_freq(midi: float, a4: float = 440.0) -> float:
    return a4 * 2.0 ** ((midi - 69.0) / 12.0)


def freq_to_midi(freq: float, a4: float = 440.0) -> float:
    return 69.0 + 12.0 * math.log2(freq / a4)


def midi_to_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def name_to_midi(name: str) -> int:
    m = re.fullmatch(r"\s*([A-Ga-g])([#b]?)(-?\d+)\s*", name)
    if not m:
        raise ValueError(f"Bad note name: {name!r}")
    letter, acc, octave = m.groups()
    semis = _BASE[letter.upper()] + (1 if acc == "#" else -1 if acc == "b" else 0)
    return (int(octave) + 1) * 12 + semis


def cents_between(freq: float, target: float) -> float:
    """Signed cents of `freq` relative to `target` (+ = sharp, - = flat)."""
    return 1200.0 * math.log2(freq / target)


@dataclass(frozen=True)
class NoteReading:
    name: str          # "A4" or "Ga'"
    target_hz: float   # frequency of the nearest note in this tuning
    cents: float       # + sharp / - flat versus target_hz
    semitone: int      # semitones above the tonic (Sa) of that nearest note


class Tuning:
    """Maps frequencies <-> notes for a chosen mode, tonic and A4 reference."""

    def __init__(self, mode: str = WESTERN, tonic_midi: int = 72, a4: float = 440.0):
        if mode not in (WESTERN, SARGAM):
            raise ValueError(f"Unknown mode {mode!r}")
        if not 400.0 <= a4 <= 480.0:
            raise ValueError("a4 must be between 400 and 480 Hz")
        self.mode = mode
        self.tonic_midi = int(tonic_midi)
        self.a4 = float(a4)
        self.tonic_hz = midi_to_freq(self.tonic_midi, self.a4)

    # ----- semitone offset (from tonic) -> frequency / name -----
    def target_freq(self, semitone: int) -> float:
        if self.mode == WESTERN:
            return midi_to_freq(self.tonic_midi + semitone, self.a4)
        octave, degree = divmod(int(semitone), 12)
        return self.tonic_hz * (2.0 ** octave) * JUST_RATIOS[degree]

    def degree_name(self, semitone: int) -> str:
        if self.mode == WESTERN:
            return midi_to_name(self.tonic_midi + int(semitone))
        octave, degree = divmod(int(semitone), 12)
        mark = "'" * octave if octave > 0 else "," * (-octave)
        return SARGAM_NAMES[degree] + mark

    # ----- frequency -> nearest note -----
    def analyze(self, freq: float) -> NoteReading:
        if not (freq > 0.0) or math.isinf(freq) or math.isnan(freq):
            raise ValueError("freq must be a positive finite number")
        if self.mode == WESTERN:
            n = int(round(freq_to_midi(freq, self.a4)))
            target = midi_to_freq(n, self.a4)
            return NoteReading(midi_to_name(n), target, cents_between(freq, target),
                               n - self.tonic_midi)
        est = int(round(12.0 * math.log2(freq / self.tonic_hz)))
        best = None
        for s in (est - 1, est, est + 1):
            target = self.target_freq(s)
            c = cents_between(freq, target)
            if best is None or abs(c) < abs(best[1]):
                best = (s, c, target)
        s, c, target = best
        return NoteReading(self.degree_name(s), target, c, s)
