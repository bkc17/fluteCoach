"""Bansuri finger positions for the sargam notes (pure data + logic, no Qt).

Model: a 6-hole bansuri. Holes are numbered 1..6 starting at the hole nearest
the mouth-piece (hole 1) and ending at the hole nearest the closed end (hole 6).

Convention used (the common Hindustani bansuri chart, where covering every
hole gives Pa, the lowest note):

    Pa   all 6 holes covered
    Dha  hole 1 open
    Ni   holes 1-2 open
    Sa   holes 1-3 open
    Re   holes 1-4 open
    Ga   holes 1-5 open
    MA   all 6 holes open (tivra Ma)

Not covered yet (they need half-hole fingerings, which are hard to show as a
simple on/off picture): shuddh Ma, komal Re / Ga / Dha / Ni.

This table is a starting point. It must be checked against your dad's flute
and teacher before relying on it. A different flute may use a different
convention (for example, all holes covered = Sa), so the mapping is kept in
one place.
"""
from __future__ import annotations

from typing import Dict, List, Optional

HOLES = 6

# number of holes open counting from hole 1 (nearest the mouth-piece)
OPEN_FROM_MOUTH: Dict[str, int] = {
    "Pa": 0,
    "Dha": 1,
    "Ni": 2,
    "Sa": 3,
    "Re": 4,
    "Ga": 5,
    "MA": 6,
}


def hole_states(swara: Optional[str]) -> Optional[List[bool]]:
    """Open/closed state for holes 1..6 (index 0 = hole 1, nearest the mouth-piece).
    True = open. Returns None when the swara has no simple on/off fingering."""
    if swara is None or swara not in OPEN_FROM_MOUTH:
        return None
    n = OPEN_FROM_MOUTH[swara]
    return [i < n for i in range(HOLES)]


def describe(swara: Optional[str]) -> str:
    states = hole_states(swara)
    if states is None:
        return "Half-hole note: no picture yet."
    open_nums = [str(i + 1) for i, o in enumerate(states) if o]
    if not open_nums:
        return "All holes covered."
    if len(open_nums) == HOLES:
        return "All holes open."
    return f"Open holes: {', '.join(open_nums)} (from mouth-piece)."
