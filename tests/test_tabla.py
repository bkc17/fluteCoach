import unittest

import numpy as np

from flute_coach.tabla.player import TablaPlayer
from flute_coach.tabla.synth import DAYAN_HZ, TAALS, BolBank, dayan_target, render_cycle

SR = 44100


def run(player, seconds, block=512):
    frames_total = int(seconds * SR)
    out = []
    done = 0
    while done < frames_total:
        n = min(block, frames_total - done)
        buf = np.zeros((n, 2), dtype=np.float32)
        player._callback(buf, n)
        out.append(buf.copy())
        done += n
    return np.concatenate(out), done


class TestSynth(unittest.TestCase):
    def test_dayan_target_keeps_the_note_and_stays_near_the_drum(self):
        for hz in (60, 110, 233, 261.6, 466.16, 523.25, 880, 1760):
            f = dayan_target(hz)
            self.assertLessEqual(f, DAYAN_HZ * 2 ** 0.5 + 1e-6)
            self.assertGreaterEqual(f, DAYAN_HZ / 2 ** 0.5 - 1e-6)
            self.assertAlmostEqual(abs(np.log2(hz / f) - round(np.log2(hz / f))), 0, places=6)

    def test_all_bols_finite_and_bounded(self):
        bank = BolBank(SR, 523.25)
        names = {b for t in TAALS.values() for b in t.bols if b != "-"}
        for n in names:
            w = bank.get(n)
            self.assertTrue(np.all(np.isfinite(w)), n)
            self.assertGreater(np.max(np.abs(w)), 0.05, n)
            self.assertLessEqual(np.max(np.abs(w)), 1.0, n)
            self.assertAlmostEqual(w[-1], 0.0, places=2)
        with self.assertRaises(ValueError):
            bank.get("bogus")

    def test_cycle_length_and_every_beat_sounds(self):
        bank = BolBank(SR, 523.25)
        for name, taal in TAALS.items():
            for bpm in (30, 60, 100, 240):
                buf = render_cycle(taal, bank, bpm)
                spb = SR * 60 / bpm
                self.assertEqual(buf.shape[0], int(round(spb * len(taal.bols))), (name, bpm))
                self.assertTrue(np.all(np.isfinite(buf)))
                self.assertLessEqual(float(np.max(np.abs(buf))), 0.9001)
                for i in range(len(taal.bols)):
                    seg = buf[int(i * spb): int(i * spb + 0.05 * SR)]
                    self.assertGreater(float(np.max(np.abs(seg))), 0.02, (name, bpm, i))

    def test_deterministic(self):
        a = render_cycle(TAALS["Keherwa (8 beats)"], BolBank(SR, 440), 90)
        b = render_cycle(TAALS["Keherwa (8 beats)"], BolBank(SR, 440), 90)
        self.assertTrue(np.array_equal(a, b))

    def test_bpm_range_checked(self):
        with self.assertRaises(ValueError):
            render_cycle(TAALS["Dadra (6 beats)"], BolBank(SR, 440), 5)


class TestPlayer(unittest.TestCase):
    def _blocks(self, p, n_blocks, block=512):
        for _ in range(n_blocks):
            buf = np.zeros((block, 2), dtype=np.float32)
            p._callback(buf, block)

    def test_beat_clock_matches_samples(self):
        for taal, bpm in (("Keherwa (8 beats)", 100.0), ("Teental (16 beats)", 97.0),
                          ("Rupak (7 beats)", 63.0), ("Dadra (6 beats)", 233.0)):
            p = TablaPlayer(samplerate=SR)
            p.set_taal(taal)
            p.set_bpm(bpm)
            n_blocks = 2500                      # about 29 s, several cycles
            self._blocks(p, n_blocks)
            expected = (n_blocks - 1) * 512 / SR * bpm / 60.0   # start of the last block
            self.assertAlmostEqual(p._pub[0], expected, delta=0.02, msg=(taal, bpm))

    def test_bpm_change_keeps_beats_continuous(self):
        p = TablaPlayer(samplerate=SR)
        p.set_bpm(60.0)
        self._blocks(p, 400)
        b1 = p._pub[0]                           # start of last 60-bpm block
        p.set_bpm(120.0)
        k2 = 300
        self._blocks(p, k2)
        b2 = p._pub[0]
        expected = b1 + 512 / SR * 1.0 + (k2 - 1) * 512 / SR * 2.0
        self.assertAlmostEqual(b2, expected, delta=0.03)
        # and back down again
        p.set_bpm(45.0)
        self._blocks(p, 200)
        b3 = p._pub[0]
        expected3 = b2 + 512 / SR * 2.0 + 199 * 512 / SR * 0.75
        self.assertAlmostEqual(b3, expected3, delta=0.03)

    def test_taal_change_resets(self):
        p = TablaPlayer(samplerate=SR)
        run(p, 3.0)
        p.set_taal("Dadra (6 beats)")
        run(p, 0.02)
        self.assertLess(p._pub[0], 1.0)
        self.assertEqual(p.cycle_beats, 6)

    def test_output_is_audible_finite_and_bounded(self):
        p = TablaPlayer(samplerate=SR)
        p.set_volume(0.5)
        p._gain_prev = 0.5
        out, _ = run(p, 5.0)
        self.assertTrue(np.all(np.isfinite(out)))
        self.assertLessEqual(float(np.max(np.abs(out))), 0.5 * 0.9001 + 1e-6)
        self.assertGreater(float(np.max(np.abs(out))), 0.05)
        self.assertTrue(np.array_equal(out[:, 0], out[:, 1]))

    def test_mute_and_volume_ramp(self):
        p = TablaPlayer(samplerate=SR)
        p.set_volume(0.8)
        p._gain_prev = 0.8
        p.set_muted(True)
        out, _ = run(p, 0.5)
        # ramps to silence within one block, then exactly zero
        self.assertEqual(float(np.max(np.abs(out[512:]))), 0.0)
        p.set_muted(False)
        out, _ = run(p, 0.5)
        self.assertGreater(float(np.max(np.abs(out))), 0.05)

    def test_small_and_odd_block_sizes(self):
        p = TablaPlayer(samplerate=SR)
        for block in (1, 7, 64, 333, 4096, 100000):
            buf = np.zeros((block, 1), dtype=np.float32)
            p._gain_prev = 0.4
            p._callback(buf, block)
            self.assertTrue(np.all(np.isfinite(buf)))

    def test_no_stale_buffer_after_sample_rate_change(self):
        p = TablaPlayer(samplerate=44100)
        p.set_bpm(100.0)                    # queues a buffer rendered at 44.1 kHz
        p._sr = 48000.0                     # what start() does for a new device ...
        p._prepare()                        # ... then renders for the new rate
        buf = np.zeros((512, 1), dtype=np.float32)
        p._callback(buf, 512)
        expected = int(round(48000 * 60 / 100.0 * 16))
        self.assertEqual(p._buf.shape[0], expected)

    def test_random_operations_fuzz(self):
        rng = np.random.default_rng(42)
        p = TablaPlayer(samplerate=SR)
        taals = list(TAALS)
        last_beat = 0.0
        for step in range(1500):
            op = rng.integers(0, 8)
            if op == 0:
                p.set_bpm(float(rng.uniform(5, 500)))        # also tests clamping
            elif op == 1:
                p.set_taal(taals[int(rng.integers(len(taals)))])
                last_beat = 0.0
            elif op == 2:
                p.set_tonic(float(rng.uniform(60, 2000)))
            elif op == 3:
                p.set_volume(float(rng.uniform(-1, 2)))
            elif op == 4:
                p.set_muted(bool(rng.integers(2)))
            block = int(rng.choice([1, 17, 128, 512, 1024, 3000]))
            buf = np.zeros((block, 2), dtype=np.float32)
            p._callback(buf, block)
            self.assertTrue(np.all(np.isfinite(buf)), step)
            self.assertLessEqual(float(np.max(np.abs(buf))), 1.0, step)
            beat = p._pub[0]
            if op != 1:
                # never runs backwards, apart from sub-sample rounding when the tempo changes
                self.assertGreaterEqual(beat, last_beat - 5e-4, step)
            last_beat = beat

    def test_set_before_prepared_is_safe(self):
        p = TablaPlayer()               # no sample rate yet
        p.set_bpm(90)
        p.set_taal("Rupak (7 beats)")
        p.set_tonic(300.0)
        p.set_volume(2.0)
        self.assertEqual(p._volume, 1.0)
        self.assertFalse(p.running)
        with self.assertRaises(ValueError):
            p.set_taal("nope")


if __name__ == "__main__":
    unittest.main()
