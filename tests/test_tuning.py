import unittest

from flute_coach.tuning import (SARGAM, WESTERN, Tuning, midi_to_name, name_to_midi,
                                midi_to_freq)


class TestNames(unittest.TestCase):
    def test_roundtrip(self):
        for m in range(24, 109):
            self.assertEqual(name_to_midi(midi_to_name(m)), m)

    def test_known(self):
        self.assertEqual(name_to_midi("A4"), 69)
        self.assertEqual(name_to_midi("C4"), 60)
        self.assertEqual(name_to_midi("Bb3"), 58)
        self.assertEqual(name_to_midi("c#5"), 73)
        self.assertEqual(midi_to_name(72), "C5")
        with self.assertRaises(ValueError):
            name_to_midi("H4")


class TestWestern(unittest.TestCase):
    def setUp(self):
        self.t = Tuning(WESTERN, name_to_midi("C5"), 440.0)

    def test_a4(self):
        r = self.t.analyze(440.0)
        self.assertEqual(r.name, "A4")
        self.assertAlmostEqual(r.cents, 0.0, places=6)
        self.assertEqual(r.semitone, 69 - 72)

    def test_cents_sign(self):
        r = self.t.analyze(440.0 * 2 ** (20 / 1200))
        self.assertEqual(r.name, "A4")
        self.assertAlmostEqual(r.cents, 20.0, places=6)
        r = self.t.analyze(440.0 * 2 ** (-20 / 1200))
        self.assertAlmostEqual(r.cents, -20.0, places=6)

    def test_boundary_rounds_to_nearest(self):
        r = self.t.analyze(440.0 * 2 ** (51 / 1200))
        self.assertEqual(r.name, "A#4")
        self.assertAlmostEqual(r.cents, -49.0, places=6)

    def test_target_and_degree(self):
        self.assertAlmostEqual(self.t.target_freq(0), midi_to_freq(72), places=9)
        self.assertAlmostEqual(self.t.target_freq(12), midi_to_freq(84), places=9)
        self.assertEqual(self.t.degree_name(0), "C5")
        self.assertEqual(self.t.degree_name(7), "G5")

    def test_a4_reference(self):
        t = Tuning(WESTERN, 69, 442.0)
        self.assertAlmostEqual(t.analyze(442.0).cents, 0.0, places=6)

    def test_bad_input(self):
        for bad in (0.0, -5.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                self.t.analyze(bad)
        with self.assertRaises(ValueError):
            Tuning("klingon")
        with self.assertRaises(ValueError):
            Tuning(WESTERN, 72, 300.0)


class TestSargam(unittest.TestCase):
    def setUp(self):
        self.t = Tuning(SARGAM, name_to_midi("D4"), 440.0)
        self.sa = self.t.tonic_hz

    def test_names(self):
        names = [self.t.degree_name(s) for s in range(12)]
        self.assertEqual(names, ["Sa", "re", "Re", "ga", "Ga", "Ma", "MA", "Pa", "dha", "Dha", "ni", "Ni"])
        self.assertEqual(self.t.degree_name(12), "Sa'")
        self.assertEqual(self.t.degree_name(19), "Pa'")
        self.assertEqual(self.t.degree_name(24), "Sa''")
        self.assertEqual(self.t.degree_name(-1), "Ni,")
        self.assertEqual(self.t.degree_name(-12), "Sa,")

    def test_just_targets(self):
        self.assertAlmostEqual(self.t.target_freq(0), self.sa)
        self.assertAlmostEqual(self.t.target_freq(7), self.sa * 1.5)
        self.assertAlmostEqual(self.t.target_freq(4), self.sa * 1.25)
        self.assertAlmostEqual(self.t.target_freq(12), self.sa * 2)
        self.assertAlmostEqual(self.t.target_freq(16), self.sa * 2.5)
        self.assertAlmostEqual(self.t.target_freq(-5), self.sa * 0.75, places=6)

    def test_analyze_just_pitches_are_zero_cents(self):
        for s in range(-12, 25):
            f = self.t.target_freq(s)
            r = self.t.analyze(f)
            self.assertEqual(r.semitone, s, s)
            self.assertAlmostEqual(r.cents, 0.0, places=6)
            self.assertEqual(r.name, self.t.degree_name(s))

    def test_analyze_offset(self):
        f = self.t.target_freq(7) * 2 ** (18 / 1200)
        r = self.t.analyze(f)
        self.assertEqual(r.name, "Pa")
        self.assertAlmostEqual(r.cents, 18.0, places=6)


if __name__ == "__main__":
    unittest.main()
