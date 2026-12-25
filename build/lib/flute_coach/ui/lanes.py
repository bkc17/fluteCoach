"""Pure helpers for the note highway and tuner (no Qt, fully testable)."""
from __future__ import annotations

import math
from bisect import bisect_right
from typing import Sequence, Tuple

KOMAL_PRETTY = {"re": "Re\u266d", "ga": "Ga\u266d", "dha": "Dha\u266d", "ni": "Ni\u266d", "MA": "Ma\u266f"}


def split_octave(name: str) -> Tuple[str, int]:
    """"Sa'" -> ("Sa", 1), "Ni," -> ("Ni", -1), "C5" -> ("C5", 0)."""
    base = name.rstrip("',")
    marks = name[len(base):]
    if not marks:
        return base, 0
    return base, (len(marks) if marks[0] == "'" else -len(marks))


def pretty_swara(base: str) -> str:
    """Display form: komal notes get a flat sign, tivra Ma a sharp sign."""
    return KOMAL_PRETTY.get(base, base)


def lane_position(lane_freqs: Sequence[float], freq: float) -> float:
    """Where a frequency sits across the highway lanes, as a float lane index.

    A lane's exact target frequency gives its integer index; halfway (in pitch)
    between two lanes gives x.5. Values are clamped a little outside the ends.
    """
    n = len(lane_freqs)
    if n == 0 or not (freq > 0.0):
        raise ValueError("need lanes and a positive frequency")
    if n == 1:
        return 0.0
    lf = [math.log2(f) for f in lane_freqs]
    x = math.log2(freq)
    if x <= lf[0]:
        return max(-0.45, (x - lf[0]) / (lf[1] - lf[0]))
    if x >= lf[-1]:
        return min(n - 1 + 0.45, (n - 1) + (x - lf[-1]) / (lf[-1] - lf[-2]))
    i = bisect_right(lf, x) - 1
    return i + (x - lf[i]) / (lf[i + 1] - lf[i])


# Air support estimate: loudness mapped onto a meter. This is a proxy, not a
# pressure reading. A microphone cannot measure air pressure directly.
AIR_MIN_DB = -50.0
AIR_MAX_DB = -10.0
AIR_GOOD = (-36.0, -14.0)      # level band where the air is usually well supported


def air_fraction(level_db: float) -> float:
    """0..1 position of a level on the air meter."""
    return max(0.0, min(1.0, (level_db - AIR_MIN_DB) / (AIR_MAX_DB - AIR_MIN_DB)))


def air_in_band(level_db: float) -> bool:
    return AIR_GOOD[0] <= level_db <= AIR_GOOD[1]
