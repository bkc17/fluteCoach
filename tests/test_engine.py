import math
import unittest

import numpy as np

from flute_coach.audio.engine import AudioInput
from flute_coach.exercises.library import build_library
from flute_coach.exercises.session import ExerciseSession

from flute_coach.tuning import SARGAM, WESTERN, Tuning, name_to_midi
from tests.helpers import flute_tone

SR = 44100


class FakeClock:
    running = True
    output_latency_s = 0.0
    extra_offset_s = 0.0

    def __init__(self, bpm):
        self.bpm = bpm
        self.now = 0.0

    def beat_now(self):
        return self.now


def render_performance(session, bpm, sr=SR, late_s=0.0, cents=0.0, noise=0.05, level=0.2):
    """Audio of someone playing the session's exercise; note times follow the beat."""
    total_s = (session.end_beat + 3) * 60.0 / bpm
    n = int(total_s * sr)
    x = np.zeros(n, dtype=np.float64)
    for slot in session.slots:
        if slot.semitone is None:
            continue
        a = int((slot.start * 60.0 / bpm + late_s + 0.02) * sr)    # tiny gap between notes
        b = int((slot.end * 60.0 / bpm + late_s - 0.03) * sr)
        f = slot.target_hz * 2 ** (cents / 1200)
        tone = flute_tone(f, sr, b - a, noise=noise, level=level, seed=slot.index).astype(np.float64)
        env = np.minimum(1.0, np.arange(b - a) / (0.03 * sr))          # soft attack
        x[a:b] += tone * env
    return x.astype(np.float32)


def run_pipeline(session, audio, bpm, sr=SR, block=512, out_latency=0.0, offset=0.0):
    clock = FakeClock(bpm)
    clock.output_latency_s = out_latency
    clock.extra_offset_s = offset
    got = []
    ai = AudioInput(got.append, clock=clock, samplerate=sr)
    frames = []
    for i in range(0, len(audio) - block + 1, block):
        clock.now = (i + block) / sr * bpm / 60.0
        fr = ai.process_block(audio[i:i + block])
        if fr is not None:
            frames.append(fr)
            session.push(fr)
    return frames


class TestProcessBlock(unittest.TestCase):
    def test_no_frames_until_buffer_full_and_hop_spacing(self):
        ai = AudioInput(lambda f: None, samplerate=SR, hop=1024)
        need = ai._det.frame_size
        x = flute_tone(440, SR, 20000)
        frames = []
        pos = 0
        while pos + 256 <= len(x):
            fr = ai.process_block(x[pos:pos + 256])
            pos += 256
            if fr:
                frames.append((pos, fr))
        self.assertGreater(len(frames), 10)
        self.assertGreaterEqual(frames[0][0], need)
        gaps = [b[0] - a[0] for a, b in zip(frames, frames[1:])]
        self.assertTrue(all(g == 1024 for g in gaps), set(gaps))
        for _, f in frames:
            self.assertAlmostEqual(f.freq, 440, delta=1.0)
            self.assertIsNone(f.beat)               # no clock

    def test_odd_and_huge_blocks(self):
        for block in (1, 37, 1000, 5000, 30000):
            ai = AudioInput(lambda f: None, samplerate=SR, hop=1024)
            x = flute_tone(660, SR, 60000)
            got = []
            for i in range(0, len(x), block):
                fr = ai.process_block(x[i:i + block])
                if fr:
                    got.append(fr)
            self.assertGreater(len(got), 0, block)
            self.assertAlmostEqual(got[-1].freq, 660, delta=1.5, msg=block)

    def test_level_and_silence(self):
        ai = AudioInput(lambda f: None, samplerate=SR)
        got = [f for f in (ai.process_block(np.zeros(1024, np.float32)) for _ in range(10)) if f]
        self.assertTrue(got)
        self.assertTrue(all(f.freq is None and f.level_db < -100 for f in got))
        x = flute_tone(500, SR, 8192, level=0.1)
        fr = [f for f in (ai.process_block(x[i:i + 1024]) for i in range(0, 8192, 1024)) if f][-1]
        self.assertAlmostEqual(fr.level_db, 20 * math.log10(0.1 * 0.62), delta=2.5)


class TestEndToEnd(unittest.TestCase):
    def _run(self, key, mode, tonic, bpm, **kw):
        ex = next(e for e in build_library() if e.key == key)
        s = ExerciseSession(ex, Tuning(mode, name_to_midi(tonic), 440.0), start_beat=2.0)
        audio = render_performance(s, bpm, **kw)
        run_pipeline(s, audio, bpm)
        return s

    def test_every_exercise_scores_all_hits_western(self):
        for ex in build_library():
            s = self._run(ex.key, WESTERN, "C5", 80.0)
            sm = s.summary()
            self.assertEqual(sm.hits, sm.total, (ex.key, [r.verdict for r in s.results]))
            self.assertTrue(s.is_done)

    def test_sargam_mode_with_just_intonation(self):
        for tonic in ("D4", "G4", "C5"):
            s = self._run("scale", SARGAM, tonic, 90.0)
            sm = s.summary()
            self.assertEqual(sm.hits, sm.total, (tonic, [r.verdict for r in s.results]))

    def test_all_phrases_ragas_and_songs_in_sargam_mode(self):
        for ex in build_library():
            if ex.category == "Warm-ups":
                continue
            s = self._run(ex.key, SARGAM, "D4", 70.0)
            sm = s.summary()
            self.assertEqual(sm.hits, sm.total, (ex.key, [r.verdict for r in s.results]))

    def test_slow_and_fast_tempos(self):
        for bpm in (40.0, 60.0, 120.0, 160.0):
            s = self._run("scale", WESTERN, "C5", bpm)
            sm = s.summary()
            self.assertEqual(sm.hits, sm.total, (bpm, [r.verdict for r in s.results]))

    def test_late_player_within_tolerance(self):
        s = self._run("scale", WESTERN, "C5", 80.0, late_s=0.12)
        sm = s.summary()
        self.assertEqual(sm.hits, sm.total, [r.verdict for r in s.results])

    def test_sharp_player_detected(self):
        s = self._run("scale", WESTERN, "C5", 80.0, cents=40.0)
        self.assertTrue(all(r.verdict == "sharp" for r in s.results),
                        [(r.verdict, r.cents) for r in s.results])
        s = self._run("scale", WESTERN, "C5", 80.0, cents=-40.0)
        self.assertTrue(all(r.verdict == "flat" for r in s.results))

    def test_breathy_player_gets_airy_advice_but_still_hits(self):
        s = self._run("long_tones", WESTERN, "C5", 80.0, noise=0.4)
        self.assertTrue(any(a.code == "airy" for r in s.results for a in r.advice))

    def test_silent_player_all_missed(self):
        ex = next(e for e in build_library() if e.key == "scale")
        s = ExerciseSession(ex, Tuning(WESTERN, name_to_midi("C5"), 440.0), start_beat=2.0)
        audio = np.zeros(int((s.end_beat + 3) * 60 / 80 * SR), dtype=np.float32)
        run_pipeline(s, audio, 80.0)
        self.assertTrue(all(r.verdict == "missed" for r in s.results))

    def test_other_sample_rates(self):
        for sr in (48000, 96000):
            ex = next(e for e in build_library() if e.key == "scale")
            s = ExerciseSession(ex, Tuning(WESTERN, name_to_midi("C5"), 440.0), start_beat=2.0)
            audio = render_performance(s, 80.0, sr=sr)
            run_pipeline(s, audio, 80.0, sr=sr, block=1024)
            sm = s.summary()
            self.assertEqual(sm.hits, sm.total, sr)


class TestLatencyCompensation(unittest.TestCase):
    """A player who stays in sync with what they HEAR is late by the output latency."""

    def _score(self, late_s, out_latency, offset=0.0, bpm=80.0):
        ex = next(e for e in build_library() if e.key == "scale")
        s = ExerciseSession(ex, Tuning(WESTERN, name_to_midi("C5"), 440.0), start_beat=2.0)
        audio = render_performance(s, bpm, late_s=late_s)
        run_pipeline(s, audio, bpm, out_latency=out_latency, offset=offset)
        return s.summary()

    def test_bluetooth_style_latency_is_compensated(self):
        for lat in (0.05, 0.15, 0.25, 0.30, 0.60):
            sm = self._score(late_s=lat, out_latency=lat)
            self.assertEqual(sm.hits, sm.total, lat)

    def test_without_compensation_it_would_fail(self):         # test sensitivity control
        sm = self._score(late_s=0.60, out_latency=0.0)
        self.assertLess(sm.hits, sm.total)

    def test_user_sync_offset_works(self):
        sm = self._score(late_s=0.20, out_latency=0.0, offset=0.20)
        self.assertEqual(sm.hits, sm.total)

    def test_overcompensation_fails(self):
        sm = self._score(late_s=0.0, out_latency=0.60)
        self.assertLess(sm.hits, sm.total)


if __name__ == "__main__":
    unittest.main()
