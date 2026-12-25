import math
import unittest

from flute_coach.audio.types import Frame
from flute_coach.exercises.library import build_library, Exercise, ExNote
from flute_coach.exercises.session import ExerciseSession, COUNT_IN, PLAYING, DONE
from flute_coach.feedback.rules import FLAT, HIT, MISSED, SHARP, WRONG, format_result
from flute_coach.tuning import SARGAM, WESTERN, Tuning, name_to_midi

BPM = 60.0
DT_BEAT = 0.02          # frame spacing in beats (20 ms at 60 bpm)


def codes(result):
    return [a.code for a in result.advice]


def simulate(session, player, bpm=BPM, lag_beats=0.0, tail=2.0):
    """player(beat, slot) -> (freq|None, clarity, level_db). Frames are stamped with
    the 'heard' beat; `lag_beats` makes the player late relative to the clock."""
    beat = session.first_beat - 4.0
    end = session.end_beat + tail
    while beat < end:
        slot_idx = session.current_slot(beat - lag_beats)
        slot = session.slots[slot_idx] if slot_idx is not None else None
        freq, clar, lvl = player(beat - lag_beats, slot)
        session.push(Frame(beat * 60.0 / bpm, beat, freq, clar, lvl))
        beat += DT_BEAT
    return session


def perfect(cents=0.0, clarity=0.97, level=-25.0):
    def f(beat, slot):
        if slot is None or slot.semitone is None:
            return None, 0.0, -90.0
        return slot.target_hz * 2 ** (cents / 1200), clarity, level
    return f


def make(exercise_key="scale", mode=WESTERN, tonic="C5", start=2.0):
    ex = next(e for e in build_library() if e.key == exercise_key)
    return ExerciseSession(ex, Tuning(mode, name_to_midi(tonic), 440.0), start)


class TestLibrary(unittest.TestCase):
    def test_no_adjacent_repeats_in_exercises_and_positive_beats(self):
        for ex in build_library():
            prev = "start"
            for n in ex.notes:
                self.assertGreater(n.beats, 0)
                # songs legitimately repeat a note (the player re-tongues it)
                if ex.category != "Songs" and n.semitone is not None and prev not in ("start", None):
                    self.assertNotEqual(n.semitone, prev, ex.key)
                prev = n.semitone
            lo, hi = ex.semitone_range()
            self.assertGreaterEqual(lo, -1)          # lower Ni at the lowest
            self.assertLessEqual(hi, 12)

    def test_ranges_fit_flute_for_default_key(self):
        t = Tuning(WESTERN, name_to_midi("C5"), 440.0)
        for ex in build_library():
            lo, hi = ex.semitone_range()
            self.assertGreater(t.target_freq(lo), 126)
            self.assertLess(t.target_freq(hi), 2185)


class TestSession(unittest.TestCase):
    def test_perfect_play_all_hit_every_exercise(self):
        for ex in build_library():
            s = ExerciseSession(ex, Tuning(WESTERN, name_to_midi("C5")), 2.0)
            simulate(s, perfect())
            sm = s.summary()
            n_sounded = sum(1 for n in ex.notes if n.semitone is not None)
            self.assertEqual(sm.total, n_sounded, ex.key)
            self.assertEqual(sm.hits, n_sounded, ex.key)
            self.assertEqual(len(s.results), n_sounded, ex.key)
            self.assertTrue(s.is_done)
            self.assertEqual([r.index for r in s.results], list(range(n_sounded)))

    def test_sargam_perfect(self):
        s = make("triplets", SARGAM, "D5")
        simulate(s, perfect())
        self.assertEqual(s.summary().hits, s.summary().total)
        self.assertEqual(s.results[0].label, "Sa")
        self.assertEqual(s.results[1].label, "Re")

    def test_sharp_flat_wrong_missed(self):
        for cents, verdict in ((+45, SHARP), (-45, FLAT), (+200, WRONG), (-300, WRONG)):
            s = make()
            simulate(s, perfect(cents=cents))
            self.assertTrue(all(r.verdict == verdict for r in s.results), (cents, verdict))
        # silence
        s = make()
        simulate(s, lambda b, sl: (None, 0.0, -90.0))
        self.assertTrue(all(r.verdict == MISSED for r in s.results))
        self.assertIn("quiet", codes(s.results[0]))

    def test_tolerance_edges(self):
        for cents, verdict in ((29, HIT), (-29, HIT), (31, SHARP), (-31, FLAT), (69, SHARP), (71, WRONG)):
            s = make()
            simulate(s, perfect(cents=cents))
            self.assertEqual(s.results[0].verdict, verdict, cents)

    def test_wrong_note_message_names_note(self):
        s = make("scale", WESTERN, "C5")
        simulate(s, perfect(cents=200))       # two semitones up: C5 -> D5
        self.assertIn("Heard D5, expected C5", format_result(s.results[0]))

    def test_late_player_still_scores_with_lag(self):
        s = make()
        simulate(s, perfect(), lag_beats=0.15)
        self.assertEqual(s.summary().hits, s.summary().total)

    def test_only_some_notes_missed(self):
        s = make("scale")

        def p(beat, slot):
            if slot is not None and slot.note_number in (3, 4):
                return None, 0.0, -90.0
            return perfect()(beat, slot)
        simulate(s, p)
        v = [r.verdict for r in s.results]
        self.assertEqual(v[3], MISSED)
        self.assertEqual(v[4], MISSED)
        self.assertEqual(sum(1 for x in v if x == HIT), len(v) - 2)

    def test_quality_rules(self):
        s = make("long_tones")
        simulate(s, perfect(clarity=0.7))
        self.assertIn("airy", codes(s.results[0]))

        s = make("long_tones")

        def vib(beat, slot):
            f, c, l = perfect()(beat, slot)
            if f is None:
                return f, c, l
            return f * 2 ** (25 * math.sin(2 * math.pi * 5 * beat * 60 / BPM) / 1200), c, l
        simulate(s, vib)
        self.assertIn("wobble", codes(s.results[0]))
        self.assertEqual(s.results[0].verdict, HIT)

        s = make("long_tones")

        def fade(beat, slot):
            f, c, l = perfect()(beat, slot)
            if slot is None or f is None:
                return f, c, l
            return f, c, l - 8.0 * (beat - slot.start) * 60 / BPM
        simulate(s, fade)
        self.assertIn("fade", codes(s.results[0]))

        s = make("long_tones")

        def climb(beat, slot):
            f, c, l = perfect()(beat, slot)
            if slot is None or f is None:
                return f, c, l
            dt = (beat - slot.start) * 60 / BPM
            return f * 2 ** (20 * dt / 1200), c, l + 4.0 * dt
        simulate(s, climb)
        self.assertIn("climb", codes(s.results[0]))

        s = make("long_tones")
        simulate(s, perfect(level=-60.0))
        self.assertIn("quiet", codes(s.results[0]))

        # a clean steady note produces only the "in tune" advice
        s = make("long_tones")
        simulate(s, perfect())
        self.assertEqual(codes(s.results[0]), ["in_tune"])
        self.assertEqual(format_result(s.results[0]), "1. C5: OK (+0 cents)")

    def test_state_machine(self):
        s = make()
        self.assertEqual(s.state(0.0), COUNT_IN)
        self.assertEqual(s.state(s.first_beat + 0.1), PLAYING)
        s.abort()
        self.assertEqual(s.state(0.0), DONE)
        self.assertTrue(s.is_done)
        self.assertEqual(s.push(Frame(0, 100.0, 500.0, 0.9, -20)), [])

    def test_advance_fallback_finishes_without_frames(self):
        s = make()
        s.advance(s.end_beat + 10)
        self.assertTrue(s.is_done)
        self.assertTrue(all(r.verdict == MISSED for r in s.results))
        self.assertEqual(s.results[0].advice[0].code, "no_data")

    def test_frames_without_beat_ignored(self):
        s = make()
        self.assertEqual(s.push(Frame(0, None, 500.0, 0.9, -20)), [])

    def test_count_in_frames_not_scored(self):
        s = make()
        # loud correct playing only during count-in must not count for note 1
        for i in range(100):
            b = s.first_beat - 3.0 + i * 0.02
            s.push(Frame(b, b, s.slots[0].target_hz, 0.95, -20))
        simulate(s, lambda b, sl: (None, 0.0, -90.0))
        self.assertEqual(s.results[0].verdict, MISSED)

    def test_scoring_window_geometry(self):
        ex = Exercise("t", "t", "t", (ExNote(0, 1), ExNote(0 + 4, 4), ExNote(7, 0.5)))
        s = ExerciseSession(ex, Tuning(WESTERN, 72), 0.0)
        a, b, c = s.slots
        self.assertAlmostEqual(a.win_start - a.start, 0.3)
        self.assertAlmostEqual(a.end - a.win_end, 0.1)
        self.assertAlmostEqual(b.win_start - b.start, 0.5)      # capped at half a beat
        self.assertAlmostEqual(b.end - b.win_end, 0.25)         # capped at a quarter beat
        self.assertAlmostEqual(c.win_start - c.start, 0.15)
        self.assertAlmostEqual(s.first_beat, 4.0)

    def test_attack_and_release_frames_excluded(self):
        ex = Exercise("t", "t", "t", (ExNote(0, 1),))
        s = ExerciseSession(ex, Tuning(WESTERN, 72), 0.0)
        tgt = s.slots[0].target_hz
        # correct pitch only in the first 0.25 beat (attack) and last 0.05 beat (release)
        for i in range(0, 300):
            b = s.first_beat - 1 + i * 0.01
            if s.first_beat <= b < s.first_beat + 0.25 or s.first_beat + 0.95 <= b < s.first_beat + 1.0:
                s.push(Frame(b, b, tgt, 0.95, -20))
            else:
                s.push(Frame(b, b, None, 0.0, -90))
        self.assertEqual(s.results[0].verdict, MISSED)
        self.assertEqual(s.results[0].stats.n_voiced, 0)

    def test_deterministic(self):
        outs = []
        for _ in range(2):
            s = make("triplets")
            simulate(s, perfect(cents=12, clarity=0.85))
            outs.append([format_result(r) for r in s.results])
        self.assertEqual(outs[0], outs[1])

    def test_summary_percent(self):
        s = make("scale")

        def p(beat, slot):
            if slot is not None and slot.note_number % 2 == 0:
                return perfect(cents=50)(beat, slot)
            return perfect()(beat, slot)
        simulate(s, p)
        sm = s.summary()
        self.assertEqual(sm.hits + sm.sharp, sm.total)
        self.assertAlmostEqual(sm.percent, 100.0 * sm.hits / sm.total)

    def test_custom_short_exercise_with_rest(self):
        ex = Exercise("t", "t", "t", (ExNote(0, 1), ExNote(None, 1), ExNote(7, 1)))
        s = ExerciseSession(ex, Tuning(WESTERN, 72), 0.0)
        simulate(s, perfect())
        self.assertEqual([r.label for r in s.results], ["C5", "G5"])
        self.assertEqual(s.verdicts()[1], None)


if __name__ == "__main__":
    unittest.main()
