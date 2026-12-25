"""Scoring engine for one run of an exercise.

Pure logic with no audio or GUI: feed it analysis frames (each stamped with a
beat position) and it produces per-note results. Fully deterministic and
unit-testable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..audio.breath import summarize
from ..audio.types import Frame
from ..feedback.rules import (FLAT, HIT, MISSED, SHARP, WRONG, NoteResult,
                              Thresholds, evaluate)
from ..tuning import Tuning, cents_between
from .library import Exercise

COUNT_IN = "count_in"
PLAYING = "playing"
DONE = "done"


@dataclass
class _Slot:
    index: int                 # index in exercise.notes
    start: float
    end: float
    semitone: Optional[int]
    label: str
    target_hz: Optional[float]
    win_start: float = 0.0
    win_end: float = 0.0
    frames: List[Frame] = field(default_factory=list)
    result: Optional[NoteResult] = None
    finalized: bool = False
    note_number: int = -1      # running number among sounded notes
    live_good: int = 0         # frames so far in the scoring window that were in tune
    live_seen: int = 0         # frames so far in the scoring window


@dataclass(frozen=True)
class Summary:
    total: int
    hits: int
    sharp: int
    flat: int
    wrong: int
    missed: int

    @property
    def percent(self) -> float:
        return 100.0 * self.hits / self.total if self.total else 0.0


class ExerciseSession:
    def __init__(self, exercise: Exercise, tuning: Tuning, start_beat: float,
                 thresholds: Thresholds = Thresholds(), count_in_beats: float = 4.0):
        self.exercise = exercise
        self.tuning = tuning
        self.th = thresholds
        self.first_beat = start_beat + count_in_beats
        self.slots: List[_Slot] = []
        self.aborted = False
        beat = self.first_beat
        n_sounded = 0
        for i, note in enumerate(exercise.notes):
            start, end = beat, beat + note.beats
            if note.semitone is None:
                slot = _Slot(i, start, end, None, "rest", None)
                slot.finalized = True
            else:
                skip_a = min(0.3 * note.beats, 0.5)
                skip_r = min(0.1 * note.beats, 0.25)
                slot = _Slot(i, start, end, note.semitone,
                             tuning.degree_name(note.semitone),
                             tuning.target_freq(note.semitone),
                             win_start=start + skip_a, win_end=end - skip_r,
                             note_number=n_sounded)
                n_sounded += 1
            self.slots.append(slot)
            beat = end
        self.end_beat = beat
        self.results: List[NoteResult] = []
        self._next = 0                      # first slot not yet finalized

    # ----- state -----
    def state(self, beat: float) -> str:
        if self.aborted or self.is_done:
            return DONE
        return COUNT_IN if beat < self.first_beat else PLAYING

    @property
    def is_done(self) -> bool:
        return self.aborted or self._next >= len(self.slots)

    def current_slot(self, beat: float) -> Optional[int]:
        for s in self.slots:
            if s.start <= beat < s.end:
                return s.index
        return None

    def verdicts(self) -> List[Optional[str]]:
        """Per-slot verdict (None for rests or notes not yet scored)."""
        return [s.result.verdict if s.result else None for s in self.slots]

    # ----- input -----
    def push(self, frame: Frame) -> List[NoteResult]:
        """Feed one analysis frame. Returns notes that were just completed."""
        if self.is_done or frame.beat is None:
            return []
        for s in self.slots[self._next:]:
            if s.semitone is not None and s.win_start <= frame.beat < s.win_end:
                s.frames.append(frame)
                s.live_seen += 1
                if (frame.freq is not None and frame.clarity >= self.th.min_clarity
                        and abs(cents_between(frame.freq, s.target_hz)) <= self.th.tolerance_cents):
                    s.live_good += 1
                break
            if frame.beat < s.start:
                break
        return self._finalize_until(frame.beat)

    def hold_progress(self, beat: float) -> Optional[Tuple[int, float]]:
        """(slot index, fraction of this note's frames so far that were in tune),
        for the note sounding at `beat`. None on rests, before any frame, or outside notes."""
        idx = self.current_slot(beat)
        if idx is None:
            return None
        s = self.slots[idx]
        if s.semitone is None or s.live_seen == 0:
            return None
        return idx, s.live_good / s.live_seen

    def advance(self, beat_now: float, grace: float = 0.5) -> List[NoteResult]:
        """Fallback timer: finalize notes even if no frames are arriving."""
        if self.is_done:
            return []
        return self._finalize_until(beat_now - grace)

    def abort(self) -> None:
        self.aborted = True

    def _finalize_until(self, beat: float) -> List[NoteResult]:
        new: List[NoteResult] = []
        while self._next < len(self.slots) and self.slots[self._next].end <= beat:
            slot = self.slots[self._next]
            if slot.semitone is not None and not slot.finalized:
                stats = summarize(slot.frames, slot.target_hz, self.th.min_clarity)
                verdict, cents, advice = evaluate(stats, slot.target_hz, slot.label,
                                                  self.tuning, self.th)
                slot.result = NoteResult(slot.note_number, slot.label, slot.target_hz,
                                         verdict, cents, tuple(advice), stats)
                slot.finalized = True
                self.results.append(slot.result)
                new.append(slot.result)
            self._next += 1
        return new

    # ----- results -----
    def summary(self) -> Summary:
        c = {HIT: 0, SHARP: 0, FLAT: 0, WRONG: 0, MISSED: 0}
        for r in self.results:
            c[r.verdict] += 1
        total = sum(1 for s in self.slots if s.semitone is not None)
        return Summary(total, c[HIT], c[SHARP], c[FLAT], c[WRONG], c[MISSED])
