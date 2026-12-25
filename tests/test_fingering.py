import unittest

from flute_coach.fingering.bansuri import HOLES, OPEN_FROM_MOUTH, describe, hole_states


class TestBansuriTable(unittest.TestCase):
    def test_pa_covered_and_tivra_ma_open(self):
        self.assertEqual(hole_states("Pa"), [False] * HOLES)
        self.assertEqual(hole_states("MA"), [True] * HOLES)

    def test_open_count_is_strictly_increasing_up_the_scale(self):
        order = ["Pa", "Dha", "Ni", "Sa", "Re", "Ga", "MA"]
        counts = [sum(hole_states(n)) for n in order]
        self.assertEqual(counts, sorted(counts))
        self.assertEqual(len(set(counts)), len(counts))

    def test_states_are_prefix_from_mouth(self):
        for n in OPEN_FROM_MOUTH:
            st = hole_states(n)
            k = sum(st)
            self.assertEqual(st, [i < k for i in range(HOLES)], n)

    def test_half_hole_notes_have_no_diagram(self):
        for n in ("Ma", "re", "Re_", "ga", "Ga_", "dha", "ni", None, "C5"):
            self.assertIsNone(hole_states(n), n)
        self.assertIn("Half-hole", describe("ma"))

    def test_descriptions(self):
        self.assertEqual(describe("Pa"), "All holes covered.")
        self.assertEqual(describe("MA"), "All holes open.")
        self.assertEqual(describe("Sa"), "Open holes: 1, 2, 3 (from mouth-piece).")


if __name__ == "__main__":
    unittest.main()
