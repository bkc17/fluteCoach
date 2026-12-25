import unittest

from flute_coach.exercises.alankara import (ALANKARA, CUSTOM, DOWN, GROUP_SIZES, PATTERNS, PYRAMID, UP,
                                            build_alankara, group_rows, transposed_rows)


class TestPatterns(unittest.TestCase):
    def test_pyramid_counts(self):
        self.assertEqual(len(group_rows(4, PYRAMID)), 9)       # 5 up + 4 down
        self.assertEqual(len(group_rows(5, PYRAMID)), 7)       # 4 up + 3 down
        self.assertEqual(len(group_rows(6, PYRAMID)), 5)       # 3 up + 2 down
        self.assertEqual(len(group_rows(3, PYRAMID)), 11)      # 6 up + 5 down

    def test_pyramid_shape(self):
        rows = group_rows(4, PYRAMID)
        self.assertEqual(rows[0], [0, 2, 4, 5])                # Sa Re Ga Ma
        self.assertEqual(rows[4], [7, 9, 11, 12])              # Pa Dha Ni Sa'
        self.assertEqual(rows[-1], [0, 2, 4, 5])               # back down to Sa Re Ga Ma
        self.assertEqual(rows.count([7, 9, 11, 12]), 1)        # the top row appears once

    def test_up_and_down(self):
        self.assertEqual(group_rows(5, UP)[0], [0, 2, 4, 5, 7])
        self.assertEqual(group_rows(5, UP)[-1], [5, 7, 9, 11, 12])
        self.assertEqual(group_rows(5, DOWN)[0], [5, 7, 9, 11, 12])

    def test_every_row_has_the_group_size_and_stays_in_range(self):
        for size in GROUP_SIZES:
            for pattern in (PYRAMID, UP, DOWN):
                for row in group_rows(size, pattern):
                    self.assertEqual(len(row), size)
                    self.assertTrue(all(0 <= x <= 12 for x in row))

    def test_bad_size_and_pattern(self):
        with self.assertRaises(ValueError):
            group_rows(1, PYRAMID)
        with self.assertRaises(ValueError):
            group_rows(4, "nonsense")


class TestCustomPattern(unittest.TestCase):
    def test_moves_by_scale_degree(self):
        rows = transposed_rows([0, 2, 4, 2, 0])
        self.assertEqual(rows[0], [0, 2, 4, 2, 0])             # Sa Re Ga Re Sa
        self.assertEqual(rows[1], [2, 4, 5, 4, 2])             # Re Ga Ma Ga Re
        self.assertEqual(rows[2], [4, 5, 7, 5, 4])             # Ga Ma Pa Ma Ga

    def test_keeps_komal_offsets(self):
        # komal Re (1 semitone above Sa) keeps its offset when the pattern moves up
        rows = transposed_rows([0, 1, 0])
        self.assertEqual(rows[1], [2, 3, 2])

    def test_stays_in_range_and_needs_two_notes(self):
        for row in transposed_rows([0, 4, 7]):
            self.assertLessEqual(max(row), 12)
        with self.assertRaises(ValueError):
            transposed_rows([0])

    def test_build_custom_and_bad_input(self):
        e = build_alankara(pattern=CUSTOM, custom_text="Sa Re Ga Re Sa")
        self.assertEqual(e.category, ALANKARA)
        self.assertIn("Sa Re Ga Re Sa", e.description)
        with self.assertRaises(ValueError):
            build_alankara(pattern=CUSTOM, custom_text="Do Re Mi")
        with self.assertRaises(ValueError):
            build_alankara(pattern=CUSTOM, custom_text="Sa")


class TestExercise(unittest.TestCase):
    def test_note_count_and_breaths(self):
        e = build_alankara(4, PYRAMID)
        rows = group_rows(4, PYRAMID)
        self.assertEqual(len(e.notes), len(rows) * 5)           # 4 notes + 1 breath per row
        sounded = sum(1 for n in e.notes if n.semitone is not None)
        self.assertEqual(sounded, len(rows) * 4)
        self.assertEqual(e.total_beats, len(rows) * 5)          # one beat per note and per breath

    def test_all_patterns_build(self):
        for size in GROUP_SIZES:
            for pattern in PATTERNS:
                if pattern == CUSTOM:
                    build_alankara(size, pattern, "Sa Re Ga Ma")
                else:
                    build_alankara(size, pattern)


if __name__ == "__main__":
    unittest.main()
