import unittest

from flute_coach.tuning import SARGAM, Tuning
from flute_coach.ui.lanes import lane_position, pretty_swara, split_octave


class TestLanes(unittest.TestCase):
    def test_split_octave(self):
        self.assertEqual(split_octave("Sa"), ("Sa", 0))
        self.assertEqual(split_octave("Sa'"), ("Sa", 1))
        self.assertEqual(split_octave("Pa''"), ("Pa", 2))
        self.assertEqual(split_octave("Ni,"), ("Ni", -1))
        self.assertEqual(split_octave("C5"), ("C5", 0))
        self.assertEqual(split_octave("A#4"), ("A#4", 0))

    def test_every_sargam_name_round_trips(self):
        t = Tuning(SARGAM, 72)
        for s in range(-12, 25):
            base, octv = split_octave(t.degree_name(s))
            self.assertEqual(octv, s // 12)

    def test_pretty(self):
        self.assertEqual(pretty_swara("Re"), "Re")
        self.assertEqual(pretty_swara("re"), "Re\u266d")
        self.assertEqual(pretty_swara("MA"), "Ma\u266f")
        self.assertEqual(pretty_swara("C5"), "C5")

    def test_lane_position(self):
        lanes = [100.0, 200.0, 400.0, 800.0]
        for i, f in enumerate(lanes):
            self.assertAlmostEqual(lane_position(lanes, f), i, places=9)
        self.assertAlmostEqual(lane_position(lanes, 200 * 2 ** 0.5), 1.5, places=9)
        self.assertAlmostEqual(lane_position(lanes, 400 * 2 ** 0.25), 2.25, places=9)
        self.assertEqual(lane_position(lanes, 10.0), -0.45)             # clamped
        self.assertEqual(lane_position(lanes, 1e5), 3.45)
        self.assertEqual(lane_position([300.0], 500.0), 0.0)
        with self.assertRaises(ValueError):
            lane_position([], 100.0)
        with self.assertRaises(ValueError):
            lane_position(lanes, 0.0)

    def test_monotonic_on_real_lanes(self):
        t = Tuning(SARGAM, 72)
        lanes = [t.target_freq(s) for s in (0, 2, 4, 5, 7, 9, 11, 12)]
        prev = -1.0
        for k in range(0, 1400):
            f = lanes[0] * 2 ** (k / 1200)
            pos = lane_position(lanes, f)
            self.assertGreaterEqual(pos, prev - 1e-12)
            prev = pos
        # a sargam note a few cents sharp stays inside its own lane
        for i, s in enumerate((0, 2, 4, 5, 7, 9, 11, 12)):
            pos = lane_position(lanes, t.target_freq(s) * 2 ** (20 / 1200))
            self.assertTrue(i < pos < i + 0.5, (s, pos))


class TestDisplayNames(unittest.TestCase):
    def test_no_commas_or_apostrophes_ever_shown(self):
        from flute_coach.notation import display_name
        t = Tuning(SARGAM, 70)
        for s in range(-24, 25):
            shown = display_name(t.degree_name(s))
            self.assertNotIn(",", shown, s)
            self.assertNotIn("'", shown, s)

    def test_specific_forms(self):
        from flute_coach.notation import DOT_ABOVE, DOT_BELOW, FLAT, SHARP, display_name
        self.assertEqual(display_name("Sa"), "Sa")
        self.assertEqual(display_name("Pa,"), "Pa" + DOT_BELOW)
        self.assertEqual(display_name("Ni,,"), "Ni" + DOT_BELOW * 2)
        self.assertEqual(display_name("Sa'"), "Sa" + DOT_ABOVE)
        self.assertEqual(display_name("re"), "Re" + FLAT)
        self.assertEqual(display_name("MA"), "Ma" + SHARP)
        self.assertEqual(display_name("C5"), "C5")
        self.assertEqual(display_name("A#4"), "A#4")

    def test_sa_label_shows_flat_spelling(self):
        from flute_coach.notation import sa_label
        from flute_coach.tuning import midi_to_name
        self.assertEqual(sa_label(70, midi_to_name), "A#4  /  Bb4")
        self.assertEqual(sa_label(72, midi_to_name), "C5")

    def test_feedback_text_has_no_commas(self):
        from flute_coach.exercises.session import ExerciseSession
        from flute_coach.exercises.library import Exercise, ExNote
        from flute_coach.feedback.rules import format_result
        from flute_coach.audio.types import Frame
        t = Tuning(SARGAM, 70)
        ex = Exercise("t", "t", "t", (ExNote(-1, 1), ExNote(-5, 1)))
        s = ExerciseSession(ex, t, 0.0)
        for i in range(400):
            b = s.first_beat - 1 + i * 0.01
            s.push(Frame(b, b, t.target_freq(-5) * 1.1, 0.95, -20))
        s.advance(s.end_beat + 2)
        import re
        sargam_mark = re.compile(r"\b(Sa|Re|Ga|Ma|Pa|Dha|Ni|re|ga|dha|ni|MA)[,']")
        for r in s.results:
            self.assertIsNone(sargam_mark.search(format_result(r)), format_result(r))


if __name__ == "__main__":
    unittest.main()
