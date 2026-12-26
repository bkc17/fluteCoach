"""Checks on the rendered audio that can be measured: tuning, bass placement, level."""
import unittest

import numpy as np

from flute_coach.tabla.synth import SAMPLES, TAALS, BolBank, dayan_target, render_cycle

SR = 44100
TEENTAL = TAALS["Teental (16 beats)"]


def spectrum(x):
    n = 1 << 17
    return np.fft.rfftfreq(n, 1 / SR), np.abs(np.fft.rfft(x[:n] * np.hanning(min(len(x), n)), n))


class TestRecordedTabla(unittest.TestCase):
    def test_sample_files_ship_with_credits(self):
        for name in ("na", "tin", "tas", "tun", "te", "re", "ge", "ke"):
            self.assertTrue((SAMPLES / f"{name}.wav").is_file(), name)
        self.assertIn("Creative", (SAMPLES / "CREDITS.txt").read_text())

    def test_treble_drum_is_tuned_to_sa(self):
        for sa in (466.16, 523.25, 293.66, 349.23):              # A#, C, D, F
            f0 = dayan_target(sa)
            fr, mag = spectrum(BolBank(SR, sa).get("na")[:int(0.3 * SR)])
            peak = fr[np.argmax(mag * (fr > 100))]
            ratio = peak / f0                                    # should be a whole harmonic
            cents = 1200 * np.log2(ratio / round(ratio))
            self.assertLess(abs(cents), 35, (sa, peak, f0))

    def test_bass_drum_is_silent_in_the_khali_section(self):
        bpm = 60.0
        buf = render_cycle(TEENTAL, BolBank(SR, 466.16), bpm)
        spb = int(SR * 60 / bpm)

        def bass(i):
            fr, mag = spectrum(buf[i * spb: i * spb + int(0.3 * SR)])
            return float((mag[(fr > 70) & (fr < 170)] ** 2).sum())

        with_bass = [bass(i) for i, b in enumerate(TEENTAL.bols) if b in ("dha", "dhin")]
        without = [bass(i) for i in (9, 10, 11, 12)]             # tin tin ta tita
        self.assertGreater(min(with_bass), 20 * max(without))

    def test_no_clipping_and_every_beat_audible_at_all_tempos(self):
        for bpm in (40, 80, 160, 240):
            buf = render_cycle(TEENTAL, BolBank(SR, 466.16), bpm)
            self.assertLessEqual(float(np.abs(buf).max()), 0.9001)
            spb = SR * 60 / bpm
            for i in range(16):
                self.assertGreater(float(np.abs(buf[int(i * spb): int((i + 0.5) * spb)]).max()), 0.05, (bpm, i))


if __name__ == "__main__":
    unittest.main()
