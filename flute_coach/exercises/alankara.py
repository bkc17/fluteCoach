"""Alankaras: pyramid and up/down patterns, in groups of 3 to 6 swaras, or a pattern you type.

A pattern is played once per row, one note per beat, with one beat of breath
after each row. Rows move up the scale one scale degree at a time.
"""
from __future__ import annotations

from typing import List, Sequence

from .library import MAJOR, Exercise, ExNote, parse_phrase

ALANKARA = "Alankara"
PYRAMID = "Pyramid (up and down)"
UP = "Up only"
DOWN = "Down only"
CUSTOM = "Build my own..."
PATTERNS = [PYRAMID, UP, DOWN, CUSTOM]
GROUP_SIZES = (3, 4, 5, 6)
SCALE = list(MAJOR)          # Sa .. Sa' as semitones from Sa (0 .. 12)
TOP = 12                     # highest note allowed (upper Sa)
LOW = -1                     # lowest note allowed (lower Ni)


def _windows(size: int) -> List[List[int]]:
    if not 2 <= size <= len(SCALE):
        raise ValueError(f"Group size must be between 2 and {len(SCALE)}")
    return [SCALE[i:i + size] for i in range(len(SCALE) - size + 1)]


def group_rows(size: int, pattern: str) -> List[List[int]]:
    """Rows of `size` swaras, climbing the scale, for the built-in patterns."""
    if pattern == UP:
        return _windows(size)
    if pattern == DOWN:
        return list(reversed(_windows(size)))
    if pattern == PYRAMID:
        up = _windows(size)
        down = list(reversed(up))[1:]           # do not repeat the top row
        return up + down
    raise ValueError(f"Unknown pattern {pattern!r}")


_E = [s - 12 for s in SCALE[:-1]] + SCALE       # scale degrees from Sa- to Sa'


def _shift_degrees(x: float, steps: int) -> float:
    """Move one note `steps` scale degrees up, keeping any komal or tivra offset."""
    i = max(k for k in range(len(_E)) if _E[k] <= x)
    if i + steps >= len(_E):
        raise OverflowError
    return _E[i + steps] + (x - _E[i])


def transposed_rows(notes: Sequence[int], pattern: str = PYRAMID) -> List[List[int]]:
    """Move a typed pattern up the scale one scale degree at a time."""
    if len(notes) < 2:
        raise ValueError("A pattern needs at least two notes")
    up: List[List[int]] = []
    steps = 0
    while True:
        try:
            row = [int(_shift_degrees(x, steps)) for x in notes]
        except OverflowError:
            break
        if max(row) > TOP or min(row) < LOW:
            break
        up.append(row)
        steps += 1
    if pattern == UP:
        return up
    if pattern == DOWN:
        return list(reversed(up))
    return up + list(reversed(up))[1:]


def build_alankara(size: int = 4, pattern: str = PYRAMID, custom_text: str = "") -> Exercise:
    """Make the exercise. Raises ValueError with a readable message if the input is wrong."""
    if pattern == CUSTOM:
        seq = [n.semitone for n in parse_phrase(custom_text) if n.semitone is not None]
        rows = transposed_rows(seq, PYRAMID)
        title = "Alankara: your pattern"
        desc = (f"Your pattern {custom_text.strip()} is moved up and down the scale, "
                "one note per beat, with a breath after each row.")
    else:
        rows = group_rows(size, pattern)
        title = f"Alankara: {pattern.lower()}, {size} swaras"
        desc = (f"{size} swaras at a time, one note per beat, with a breath after each row. "
                "Keep the pitch steady as the row climbs.")
    notes: List[ExNote] = []
    for row in rows:
        notes += [ExNote(s, 1.0) for s in row] + [ExNote(None, 1.0)]
    return Exercise("alankara", title, desc, tuple(notes), ALANKARA)
