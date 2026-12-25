"""Practice exercises. Notes are semitone offsets from the tonic (Sa / key note),
so the same exercise works in both sargam and Western mode.

Songs and phrases are written as plain sargam text, for example::

    Sa Re Ga Re | Sa Re Ga Ma | Ga Ma Pa Ma | Ga Re Sa:2

Token rules: swara name (Sa re Re ga Ga Ma MA Pa dha Dha ni Ni), optional octave
marks (' = upper octave, , = lower octave), optional :beats (default 1, may be
0.5, 1.5, 2 ...). `_` is a rest. `|` is only a visual bar line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..tuning import SARGAM_NAMES

MAJOR = [0, 2, 4, 5, 7, 9, 11, 12]     # Sa Re Ga Ma Pa Dha Ni Sa'

WARMUPS = "Warm-ups"
PHRASES = "First phrases"
RAGAS = "Raga scales"
SONGS = "Songs"
CATEGORIES = [WARMUPS, PHRASES, RAGAS, SONGS]


@dataclass(frozen=True)
class ExNote:
    semitone: Optional[int]    # None = rest
    beats: float


@dataclass(frozen=True)
class Exercise:
    key: str
    title: str
    description: str
    notes: Tuple[ExNote, ...]
    category: str = WARMUPS

    @property
    def total_beats(self) -> float:
        return sum(n.beats for n in self.notes)

    def semitone_range(self) -> Tuple[int, int]:
        s = [n.semitone for n in self.notes if n.semitone is not None]
        return min(s), max(s)


_NAME_TO_SEMITONE = {name: i for i, name in enumerate(SARGAM_NAMES)}
_TOKEN = re.compile(r"(Sa|re|Re|ga|Ga|Ma|MA|Pa|dha|Dha|ni|Ni|_)([',]*)(?::(\d+(?:\.\d+)?))?")


def parse_phrase(text: str, default_beats: float = 1.0) -> List[ExNote]:
    """Parse sargam text (see module docstring) into notes."""
    notes: List[ExNote] = []
    for tok in text.replace("|", " ").split():
        m = _TOKEN.fullmatch(tok)
        if not m:
            raise ValueError(f"Bad sargam token {tok!r}")
        name, marks, beats = m.groups()
        b = float(beats) if beats else float(default_beats)
        if b <= 0:
            raise ValueError(f"Beats must be positive in {tok!r}")
        if name == "_":
            if marks:
                raise ValueError(f"A rest cannot have octave marks: {tok!r}")
            notes.append(ExNote(None, b))
            continue
        if "'" in marks and "," in marks:
            raise ValueError(f"Mixed octave marks in {tok!r}")
        octave = marks.count("'") - marks.count(",")
        notes.append(ExNote(_NAME_TO_SEMITONE[name] + 12 * octave, b))
    if not any(n.semitone is not None for n in notes):
        raise ValueError("A phrase needs at least one note")
    return notes


def _seq(semis, beats) -> List[ExNote]:
    return [ExNote(s, beats) for s in semis]


def _warmups() -> List[Exercise]:
    lib: List[Exercise] = []

    notes: List[ExNote] = []
    for s in (0, 4, 7, 12):
        notes += [ExNote(s, 4), ExNote(None, 1)]
    lib.append(Exercise("long_tones", "Long tones: Sa Ga Pa Sa'",
                        "Hold each note for 4 beats with a steady, even sound. Breathe in the rest.",
                        tuple(notes)))

    up, down = MAJOR, MAJOR[-2::-1]
    lib.append(Exercise("scale_slow", "Aroha-Avaroha, slow (2 beats)",
                        "Sa Re Ga Ma Pa Dha Ni Sa' and back down, two beats per note. Aim for an even tone and steady pitch.",
                        tuple(_seq(up + down, 2) + [ExNote(None, 2)])))
    lib.append(Exercise("scale", "Aroha-Avaroha (1 beat)",
                        "Sa Re Ga Ma Pa Dha Ni Sa' and back down, one note per beat.",
                        tuple(_seq(up + down, 1) + [ExNote(None, 1)])))

    notes = []
    for i in range(0, 6):
        notes += _seq(MAJOR[i:i + 3], 1) + [ExNote(None, 1)]
    for i in range(5, -1, -1):
        notes += _seq([MAJOR[i + 2], MAJOR[i + 1], MAJOR[i]], 1) + [ExNote(None, 1)]
    lib.append(Exercise("triplets", "Alankar: Sa Re Ga, Re Ga Ma ...",
                        "Groups of three notes climbing up, then coming back down. Rest one beat between groups.",
                        tuple(notes)))

    notes = _seq([0, 4, 7, 12, 7, 4], 1) + [ExNote(0, 2), ExNote(None, 1)]
    lib.append(Exercise("arpeggio", "Leaps: Sa Ga Pa Sa'",
                        "Wide jumps: aim for each pitch with clean, quick air changes.",
                        tuple(notes)))
    return lib


# (key, title, description, text, category)
_PHRASE_DATA = [
    ("first_phrase", "First melody: Sa Re Ga Re ...",
     "Four short lines using only Sa Re Ga Ma Pa. Breathe on each rest. Start slow, around 60 bpm.",
     "Sa Re Ga Re _ | Sa Re Ga Ma _ | Ga Ma Pa Ma _ | Ga Re Sa:2",
     PHRASES),
    ("growing", "Growing phrases (always back to Sa)",
     "Each line adds one more note before returning home to Sa. Good for steady air and smooth steps.",
     "Sa Re Sa:2 _ | Sa Re Ga Re Sa:2 _ | Sa Re Ga Ma Ga Re Sa:2 _ | Sa Re Ga Ma Pa Ma Ga Re Sa:2",
     PHRASES),
    ("coming_home", "Coming home: Pa Ma Ga Re Sa",
     "Descending lines that each end on Sa. Let the pitch settle on Sa and hold it steady.",
     "Pa Ma Ga Re Sa:2 _ | Ma Ga Re Sa:2 _ | Ga Re Sa:2 _ | Re Sa:3",
     PHRASES),
    ("bhupali", "Raag Bhupali: Sa Re Ga Pa Dha",
     "A five-note raga with no Ma or Ni. Notice how restful it sounds. Up, then down.",
     "Sa Re Ga Pa Dha Sa':2 | Dha Pa Ga Re Sa:3 _ | Sa:2 Re:2 Ga:2 Pa:2 Dha:2 Sa':3 _ | Dha:2 Pa:2 Ga:2 Re:2 Sa:4",
     RAGAS),
    ("yaman", "Raag Yaman: Ni Re Ga MA Pa Dha Ni Sa'",
     "Starts on the lower Ni and uses tivra Ma (sharp Ma, the MA lane). Up, then down.",
     "Ni, Re Ga MA Pa Dha Ni Sa':2 | Ni Dha Pa MA Ga Re Sa:3 _ | Ni,:2 Re:2 Ga:2 MA:2 Pa:2 Dha:2 Ni:2 Sa':3 _ | Ni:2 Dha:2 Pa:2 MA:2 Ga:2 Re:2 Sa:4",
     RAGAS),
    ("hot_cross_buns", "Hot Cross Buns",
     "Only three notes: Sa Re Ga. A classic first tune. Try 70 bpm.",
     "Ga Re Sa:2 | Ga Re Sa:2 | Sa:0.5 Sa:0.5 Sa:0.5 Sa:0.5 Re:0.5 Re:0.5 Re:0.5 Re:0.5 | Ga Re Sa:2",
     SONGS),
    ("twinkle", "Twinkle Twinkle Little Star",
     "Uses Sa to Dha. Two equal notes in a row: stop the air briefly between them. Try 60 bpm.",
     "Sa Sa Pa Pa Dha Dha Pa:2 | Ma Ma Ga Ga Re Re Sa:2 | Pa Pa Ma Ma Ga Ga Re:2 | "
     "Pa Pa Ma Ma Ga Ga Re:2 | Sa Sa Pa Pa Dha Dha Pa:2 | Ma Ma Ga Ga Re Re Sa:2",
     SONGS),
    ("mary_lamb", "Mary Had a Little Lamb",
     "Mostly Ga, Re and Sa, with a little Pa. Try 70 bpm.",
     "Ga Re Sa Re | Ga Ga Ga:2 | Re Re Re:2 | Ga Pa Pa:2 | Ga Re Sa Re | Ga Ga Ga Ga | Re Re Ga Re | Sa:4",
     SONGS),
    ("jingle_bells", "Jingle Bells (first line)",
     "The opening line of the chorus. Starts with a repeated Ga, then a leap to Pa and back down to Sa.",
     "Ga Ga Ga:2 | Ga Ga Ga:2 | Ga Pa Sa Re | Ga:4",
     SONGS),
    ("ode_to_joy", "Ode to Joy (Beethoven)",
     "Smooth, stepwise melody with a dotted rhythm. Try 60 bpm.",
     "Ga Ga Ma Pa | Pa Ma Ga Re | Sa Sa Re Ga | Ga:1.5 Re:0.5 Re:2 | "
     "Ga Ga Ma Pa | Pa Ma Ga Re | Sa Sa Re Ga | Re:1.5 Sa:0.5 Sa:2",
     SONGS),
    ("happy_birthday", "Happy Birthday",
     "Includes the upper Sa and the komal Ni (the Ni with a flat sign). Try 60 bpm.",
     "Sa:0.5 Sa:0.5 Re Sa Ma Ga:2 | Sa:0.5 Sa:0.5 Re Sa Pa Ma:2 | "
     "Sa:0.5 Sa:0.5 Sa' Dha Ma Ga Re:2 | ni:0.5 ni:0.5 Dha Ma Pa Ma:2",
     SONGS),
    ("raghupati", "Raghupati Raghav Raja Ram (simple version)",
     "A traditional bhajan in a simplified sargam: a rising Sa to Pa, then back down. Try 70 bpm.",
     "Sa Re Ga Ma Pa Pa Ma Ga Re:2 | Sa Re Ga Ma Pa Pa Ma Ga Re:2 | "
     "Sa Re Ga Ma Pa Pa Ma Ga Re:2 | Ga Ma Pa Pa Ma Ga Re Sa:2 | "
     "Sa Re Ga Ma Pa Pa Ma Ga Re:2 | Sa Re Ga Ma Pa Pa Ma Ga Re:2 | "
     "Ga Ma Pa Pa Ma Ga Re Sa:2 | Re Ga Ma Ga Re Sa Sa:2",
     SONGS),
]


def build_library() -> List[Exercise]:
    lib = _warmups()
    for key, title, desc, text, cat in _PHRASE_DATA:
        lib.append(Exercise(key, title, desc, tuple(parse_phrase(text)), cat))
    return lib
