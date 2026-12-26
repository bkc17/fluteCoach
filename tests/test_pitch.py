import math
import unittest

import numpy as np

from flute_coach.audio.pitch import YinPitchDetector, rms_dbfs
from flute_coach.tuning import midi_to_freq
from tests.helpers import flute_tone


class TestYin(unittest.TestCase):
    def test_accuracy_full_range(self):
        for sr in (44100, 48000, 96000):
            det = YinPitchDetector(sr)
            for midi in range(55, 97):                    # G3 .. C7
                for off in (-30, 0, 17):
                    f = midi_to_freq(midi) * 2 ** (off / 1200)
                    for ph in (0.0, 1.3, 2.9):
                        x = flute_tone(f, sr, det.frame_size + 300, phase=ph)
                        r = det.detect(x)
                        self.assertIsNotNone(r.freq, (sr, midi, off))
                        err = 1200 * math.log2(r.freq / f)
                        self.assertLess(abs(err), 3.5, (sr, midi, off, err))
                        self.assertGreater(r.clarity, 0.95)

    def test_silence_and_quiet_noise(self):
        det = YinPitchDetector(44100)
        self.assertIsNone(det.detect(np.zeros(det.frame_size)).freq)
        rng = np.random.default_rng(0)
        self.assertIsNone(det.detect(1e-4 * rng.standard_normal(det.frame_size)).freq)

    def test_loud_noise_is_unvoiced(self):
        det = YinPitchDetector(44100)
        rng = np.random.default_rng(1)
        for _ in range(20):
            r = det.detect(0.3 * rng.standard_normal(det.frame_size))
            self.assertIsNone(r.freq)

    def test_dc_offset_ignored(self):
        det = YinPitchDetector(44100)
        x = flute_tone(440, 44100, det.frame_size) + 0.3
        self.assertAlmostEqual(det.detect(x).freq, 440, delta=1.0)

    def test_breathy_but_still_correct_octave(self):
        det = YinPitchDetector(44100)
        for f in (262, 330, 440, 587, 880, 1175, 1568):
            for seed in range(10):
                x = flute_tone(f, 44100, det.frame_size, noise=0.2, seed=seed, phase=seed)
                r = det.detect(x)
                self.assertIsNotNone(r.freq)
                self.assertLess(abs(1200 * math.log2(r.freq / f)), 50, (f, seed))

    def test_clarity_drops_with_noise(self):
        det = YinPitchDetector(44100)
        c = []
        for nz in (0.0, 0.15, 0.3):
            vals = [det.detect(flute_tone(587, 44100, det.frame_size, noise=nz, seed=s)).clarity
                    for s in range(10)]
            c.append(np.mean(vals))
        self.assertGreater(c[0], c[1])
        self.assertGreater(c[1], c[2])

    def test_garbage_input_never_raises(self):
        det = YinPitchDetector(44100)
        rng = np.random.default_rng(7)
        n = det.frame_size
        cases = [np.full(n, np.nan), np.full(n, np.inf), np.full(n, -np.inf),
                 np.full(n, 1e30), np.full(n, 0.5), rng.standard_normal(n) * 1e6,
                 np.sign(np.sin(np.arange(n) * 0.05)) * 1.0,        # clipped square wave
                 np.where(np.arange(n) % 2 == 0, 1.0, -1.0)]         # Nyquist tone
        for _ in range(200):
            cases.append(rng.standard_normal(n) * 10 ** rng.uniform(-8, 2))
        for x in cases:
            r = det.detect(x)
            if r.freq is not None:
                self.assertTrue(np.isfinite(r.freq))
                self.assertGreater(r.freq, 0)
            self.assertTrue(0.0 <= r.clarity <= 1.0)
        mixed = flute_tone(440, 44100, n)
        mixed[100] = np.nan
        self.assertIsNone(det.detect(mixed).freq)

    def test_short_input_rejected(self):
        det = YinPitchDetector(44100)
        with self.assertRaises(ValueError):
            det.detect(np.zeros(100))

    def test_deterministic(self):
        det = YinPitchDetector(44100)
        x = flute_tone(500, 44100, det.frame_size, noise=0.1, seed=3)
        a, b = det.detect(x), det.detect(x.copy())
        self.assertEqual(a, b)

    def test_rms(self):
        self.assertAlmostEqual(rms_dbfs(np.ones(100)), 0.0, places=6)
        self.assertAlmostEqual(rms_dbfs(0.1 * np.ones(100)), -20.0, places=6)
        self.assertEqual(rms_dbfs(np.array([])), -120.0)
        self.assertLessEqual(rms_dbfs(np.zeros(10)), -119.0)


if __name__ == "__main__":
    unittest.main()
