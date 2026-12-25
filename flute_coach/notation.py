"""Friendly names for notes and swaras (pure, no Qt).

Internally, sargam names use ASCII octave marks (Pa, / Sa') because that is
easy to read in code. Those marks must never reach the screen. display_name()
converts them the way Indian notation does: a dot below the syllable for the
lower octave, a dot above for the upper octave, a flat sign for komal and a
sharp sign for tivra Ma. Western names (C5, A#4) are returned unchanged.
"""
from __future__ import annotations

from .tuning import SARGAM_NAMES

DOT_ABOVE = "\u0307"     # upper octave
DOT_BELOW = "\u0323"     # lower octave
FLAT = "\u266d"
SHARP = "\u266f"

_SARGAM = set(SARGAM_NAMES)
_ACCIDENTAL = {"re": FLAT, "ga": FLAT, "dha": FLAT, "ni": FLAT, "MA": SHARP}


def display_name(name: str) -> str:
    base = name.rstrip("',")
    marks = name[len(base):]
    if base not in _SARGAM:
        return name                                   # Western names, e.g. "C5", "A#4"
    core = base.capitalize()                          # "MA" -> "Ma", "dha" -> "Dha"
    upper = marks.count("'")
    lower = marks.count(",")
    dots = DOT_ABOVE * upper + DOT_BELOW * lower
    return core + dots + _ACCIDENTAL.get(base, "")


def sa_label(midi: int, midi_to_name) -> str:
    """Name for the Sa dropdown. Sharp names also show their flat spelling."""
    name = midi_to_name(midi)
    if "#" not in name:
        return name
    letter, octave = name[0], name[2:]
    return f"{name}  /  {chr(ord(letter) + 1)}b{octave}"
