import unittest

from flute_coach.audio.breath import summarize
from flute_coach.audio.types import Frame
from flute_coach.exercises.library import Exercise, ExNote
from flute_coach.exercises.session import ExerciseSession
from flute_coach.feedback.rules import Thresholds, evaluate
from flute_coach.tuning import WESTERN, Tuning, name_to_midi
from flute_coach.ui.lanes import AIR_GOOD, air_fraction, air_in_band


class TestAirMeter(unittest.TestCase):
    def test_fraction_bounds_and_monotonic(self):
        self.assertEqual(air_fraction(-80), 0.0)
        self.assertEqual(air_fraction(0), 1.0)
        vals = [air_fraction(d) for d in range(-60, 1)]
        self.assertEqual(vals, sorted(vals))

    def test_good_band(self):
        self.assertTrue(air_in_band(-25))
        self.assertTrue(air_in_band(AIR_GOOD[0]))
        self.assertFalse(air_in_band(-50))
        self.assertFalse(air_in_band(-5))


class TestLoudAdvice(unittest.TestCase):
    def _codes(self, level):
        frames = [Frame(i * 0.02, None, 440.0, 0.97, level) for i in range(40)]
        st = summarize(frames, 440.0)
        _, _, advice = evaluate(st, 440.0, "A4", Tuning(WESTERN, 69), Thresholds())
        return [a.code for a in advice]

    def test_too_loud_flagged_and_normal_not(self):
        self.assertIn("loud", self._codes(-8))
        self.assertNotIn("loud", self._codes(-20))
        self.assertNotIn("quiet", self._codes(-20))


class TestHoldProgress(unittest.TestCase):
    def _session(self):
        ex = Exercise("t", "t", "t", (ExNote(0, 2), ExNote(None, 1), ExNote(2, 2)))
        return ExerciseSession(ex, Tuning(WESTERN, name_to_midi("C5")), 0.0)

    def _feed(self, s, slot_idx, cents_fn, clarity=0.95):
        slot = s.slots[slot_idx]
        b = slot.win_start
        while b < slot.win_end:
            cents = cents_fn(b)
            f = None if cents is None else slot.target_hz * 2 ** (cents / 1200)
            s.push(Frame(b, b, f, clarity if f else 0.0, -20))
            b += 0.02

    def test_none_before_frames_and_on_rests(self):
        s = self._session()
        self.assertIsNone(s.hold_progress(s.slots[0].start + 0.5))
        self.assertIsNone(s.hold_progress(s.slots[1].start + 0.1))   # rest

    def test_fraction_tracks_in_tune_time(self):
        s = self._session()
        self._feed(s, 0, lambda b: 0.0)
        idx, frac = s.hold_progress(s.slots[0].win_end - 0.01)
        self.assertEqual(idx, 0)
        self.assertAlmostEqual(frac, 1.0)

        s = self._session()
        self._feed(s, 0, lambda b: 0.0 if b < s.slots[0].win_start + 0.6 else 60.0)
        _, frac = s.hold_progress(s.slots[0].win_end - 0.01)
        self.assertGreater(frac, 0.2)
        self.assertLess(frac, 0.8)

    def test_drifting_sharp_gives_zero(self):
        s = self._session()
        self._feed(s, 2, lambda b: 45.0)
        _, frac = s.hold_progress(s.slots[2].win_end - 0.01)
        self.assertEqual(frac, 0.0)

    def test_silence_counts_as_not_in_tune(self):
        s = self._session()
        self._feed(s, 0, lambda b: None)
        _, frac = s.hold_progress(s.slots[0].win_end - 0.01)
        self.assertEqual(frac, 0.0)


if __name__ == "__main__":
    unittest.main()
