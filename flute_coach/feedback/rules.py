"""Fixed rule table that turns measured numbers into feedback text.

Deterministic: identical NoteStats always give identical output.
All thresholds live in `Thresholds` so they can be tuned in one place after
trying the app with a real flute and microphone.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..audio.breath import NoteStats
from ..notation import display_name
from ..tuning import Tuning

HIT = "hit"
SHARP = "sharp"
FLAT = "flat"
WRONG = "wrong"
MISSED = "missed"


@dataclass(frozen=True)
class Thresholds:
    tolerance_cents: float = 30.0      # inside +/- this = in tune
    wrong_note_cents: float = 70.0     # beyond +/- this = a different note
    min_clarity: float = 0.5           # frames below this count as "no pitch"
    min_voiced_ratio: float = 0.4      # share of frames that must have a pitch
    quiet_db: float = -48.0            # median level below this = too quiet
    loud_db: float = -14.0             # median level above this = too much air
    airy_clarity: float = 0.80         # mean clarity below this = airy tone
    wobble_cents: float = 15.0         # unsteadiness above this
    fade_db_per_s: float = -4.0        # level falling faster than this
    climb_cents_per_s: float = 15.0    # pitch rising faster than this ...
    climb_db_per_s: float = 2.0        # ... while level also rising


@dataclass(frozen=True)
class Advice:
    code: str
    text: str


@dataclass(frozen=True)
class NoteResult:
    index: int                 # position among the exercise's sounded notes
    label: str                 # e.g. "Ga" or "E5"
    target_hz: float
    verdict: str
    cents: Optional[float]
    advice: Tuple[Advice, ...]
    stats: NoteStats


def evaluate(stats: NoteStats, target_hz: float, label: str, tuning: Tuning,
             th: Thresholds = Thresholds()) -> Tuple[str, Optional[float], List[Advice]]:
    advice: List[Advice] = []

    # ---- nothing usable heard ----
    if stats.n_frames == 0:
        advice.append(Advice("no_data", "No audio was received during this note."))
        return MISSED, None, advice
    if stats.median_cents is None or stats.voiced_ratio < th.min_voiced_ratio:
        if stats.level_db_median is not None and stats.level_db_median < th.quiet_db:
            advice.append(Advice("quiet", "Too quiet to hear. Blow a little more firmly or move the microphone closer."))
        elif stats.n_voiced == 0:
            advice.append(Advice("no_tone", "Heard air but no steady note. Check your lip position and aim the air across the hole."))
        else:
            advice.append(Advice("short", "The note was too short or broken. Hold it steady for the whole length."))
        return MISSED, None, advice

    cents = stats.median_cents

    # ---- a different note ----
    if abs(cents) > th.wrong_note_cents:
        heard = tuning.analyze(stats.median_freq).name
        advice.append(Advice("wrong_note", f"Heard {display_name(heard)}, expected {display_name(label)}."))
        return WRONG, cents, advice

    # ---- in tune / sharp / flat ----
    if cents > th.tolerance_cents:
        verdict = SHARP
        advice.append(Advice("sharp", f"Sharp by {cents:.0f} cents. Try slightly less air speed."))
    elif cents < -th.tolerance_cents:
        verdict = FLAT
        advice.append(Advice("flat", f"Flat by {-cents:.0f} cents. Try a little more air speed and support."))
    else:
        verdict = HIT
        advice.append(Advice("in_tune", "In tune."))

    # ---- quality notes (apply to every sounded note) ----
    if stats.level_db_median is not None and stats.level_db_median < th.quiet_db:
        advice.append(Advice("quiet", "Quite soft. A little more air will make the tone more stable."))
    if stats.level_db_median is not None and stats.level_db_median > th.loud_db:
        advice.append(Advice("loud", "Very strong air. Ease off a little, or the pitch will climb."))
    if stats.clarity_mean is not None and stats.clarity_mean < th.airy_clarity:
        advice.append(Advice("airy", "The tone is airy. Aim the air stream more precisely at the edge of the hole."))
    if stats.wobble_cents is not None and stats.wobble_cents > th.wobble_cents:
        advice.append(Advice("wobble", "The pitch wobbles. Keep the air steady."))
    if stats.level_slope_db_s is not None and stats.level_slope_db_s < th.fade_db_per_s:
        advice.append(Advice("fade", "The sound fades away. Keep the air support going to the end of the note."))
    if (stats.cents_slope_s is not None and stats.level_slope_db_s is not None
            and stats.cents_slope_s > th.climb_cents_per_s
            and stats.level_slope_db_s > th.climb_db_per_s):
        advice.append(Advice("climb", "Pitch rises as you get louder. Grow the sound without pushing the pitch up."))
    return verdict, cents, advice


VERDICT_TEXT = {
    HIT: "OK",
    SHARP: "sharp",
    FLAT: "flat",
    WRONG: "wrong note",
    MISSED: "not heard",
}


def format_result(r: NoteResult) -> str:
    n = r.index + 1
    label = display_name(r.label)
    texts = [a.text for a in r.advice if a.code != "in_tune"]
    if r.verdict == HIT:
        head = f"{n}. {label}: OK ({r.cents:+.0f} cents)"
        return head + (" - " + " ".join(texts) if texts else "")
    if r.verdict in (SHARP, FLAT):          # first advice already states the cents
        return f"{n}. {label}: " + " ".join(texts)
    return f"{n}. {label}: {VERDICT_TEXT[r.verdict]} - " + " ".join(texts)
