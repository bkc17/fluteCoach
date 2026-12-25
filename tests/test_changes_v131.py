import unittest

import numpy as np

from flute_coach.exercises.library import build_library
from flute_coach.tabla.synth import TAALS, BolBank


class TestTeentalBeat13(unittest.TestCase):
    def test_beat_13_is_tita(self):
        bols = TAALS["Teental (16 beats)"].bols
        self.assertEqual(bols[12], "tita")
        self.assertEqual(bols[11], "ta")                     # beat 12 unchanged
        self.assertEqual(bols[0], "dha")
        self.assertEqual(len(bols), 16)

    def test_tita_has_two_strokes_and_sounds(self):
        bank = BolBank(44100, 466.2)
        w = bank.get("tita")
        self.assertTrue(np.all(np.isfinite(w)))
        self.assertGreater(float(np.max(np.abs(w))), 0.05)
        # the second stroke (ta) starts after the first (ti): energy in the gap is low
        gap_start = int(0.03 * 44100)
        gap_end = int(0.07 * 44100)
        self.assertLess(float(np.max(np.abs(w[gap_start:gap_end]))),
                        0.9 * float(np.max(np.abs(w))))


class TestRestartGap(unittest.TestCase):
    def test_repeated_notes_are_marked_and_rests_are_not(self):
        from flute_coach.ui.widgets import HighwayWidget, HwItem, LaneInfo
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        w = HighwayWidget()
        lanes = [LaneInfo("Sa", 0, 0, 466.2), LaneInfo("Re", 0, 2, 523.3)]
        items = [HwItem(0, 0.0, 1.0, "Sa"), HwItem(0, 1.0, 1.0, "Sa"),   # repeat, touching
                 HwItem(1, 2.0, 1.0, "Re"), HwItem(None, 3.0, 1.0, ""),
                 HwItem(0, 4.0, 1.0, "Sa")]                             # after a rest
        w.set_exercise(lanes, items)
        self.assertEqual(w._restart, {1})

    def test_library_repeats_are_all_marked(self):
        from flute_coach.ui.widgets import HighwayWidget, HwItem, LaneInfo
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        ex = next(e for e in build_library() if e.key == "twinkle")
        lanes = [LaneInfo(str(i), 0, i, 440.0) for i in range(13)]
        beat, items = 0.0, []
        for n in ex.notes:
            items.append(HwItem(None if n.semitone is None else n.semitone, beat, n.beats, ""))
            beat += n.beats
        w = HighwayWidget()
        w.set_exercise(lanes, items)
        self.assertGreaterEqual(len(w._restart), 15)


if __name__ == "__main__":
    unittest.main()
