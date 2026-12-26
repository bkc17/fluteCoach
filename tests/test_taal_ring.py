import unittest

import numpy as np
from PySide6.QtWidgets import QApplication

from flute_coach.tabla.synth import TAALS, BolBank, render_cycle
from flute_coach.ui.taal_ring import TaalRingWidget, beat_index

TEENTAL = "Teental (16 beats)"


class TestRing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_beat_index_wraps_like_a_clock(self):
        self.assertEqual([beat_index(b, 16) for b in (0, 0.99, 1, 12.5, 15.99, 16, 33.2)],
                         [0, 0, 1, 12, 15, 0, 1])
        self.assertIsNone(beat_index(None, 16))
        self.assertIsNone(beat_index(-0.1, 16))

    def test_points_run_clockwise_from_the_top(self):
        w = TaalRingWidget()
        w.resize(600, 600)
        top, right, bottom, left = (w.point_position(i) for i in (0, 4, 8, 12))
        self.assertAlmostEqual(top.x(), 300, delta=0.01)
        self.assertLess(top.y(), 300)
        self.assertGreater(right.x(), 300)
        self.assertGreater(bottom.y(), 300)
        self.assertLess(left.x(), 300)

    def test_every_taal_paints(self):
        w = TaalRingWidget()
        w.resize(700, 560)
        for name, taal in TAALS.items():
            for beat in (None, 0.0, len(taal.bols) - 0.5):
                w.set_state(name, beat, "Play Sa")
                w.grab()

    def test_tita_is_two_strokes_half_a_beat_apart(self):
        sr, bpm = 44100, 60.0
        buf = np.abs(render_cycle(TAALS[TEENTAL], BolBank(sr, 466.2), bpm))
        spb = int(sr * 60 / bpm)
        beat13 = buf[12 * spb: 13 * spb]
        first, second = beat13[:2000].max(), beat13[spb // 2: spb // 2 + 2000].max()
        between = beat13[spb // 4: spb // 2 - 100].max()
        self.assertGreater(first, 0.1)
        self.assertGreater(second, 0.1)
        self.assertLess(between, 0.25 * min(first, second))


if __name__ == "__main__":
    unittest.main()
