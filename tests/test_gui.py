"""Headless GUI test with a fake `sounddevice` that streams in real time."""
import math
import os
import sys
import threading
import time
import types
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except Exception:                                   # pragma: no cover
    HAVE_QT = False

import numpy as np

SR = 44100


class FakeStream:
    def __init__(self, kind, callback, channels, samplerate, producer=None, **kw):
        self.kind, self.cb, self.channels, self.sr = kind, callback, channels, samplerate
        self.producer = producer
        self.latency = 0.01 if kind == "in" else 0.02
        self._run = False
        self._t = None
        self.closed = False

    def start(self):
        self._run = True
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()

    def _loop(self):
        block = 1024 if self.kind == "in" else 512
        nxt = time.perf_counter()
        while self._run:
            nxt += block / self.sr
            if self.kind == "in":
                data = np.zeros((block, 1), dtype=np.float32)
                if self.producer:
                    data[:, 0] = self.producer(block)
                self.cb(data, block, None, None)
            else:
                out = np.zeros((block, self.channels), dtype=np.float32)
                self.cb(out, block, None, None)
            d = nxt - time.perf_counter()
            if d > 0:
                time.sleep(d)

    def stop(self):
        self._run = False
        if self._t:
            self._t.join(timeout=1)

    def close(self):
        self.closed = True


def make_fake_sd(producer_factory, fail=False):
    m = types.ModuleType("sounddevice")
    m.streams = []

    def query_devices(device=None, kind=None):
        if fail:
            raise RuntimeError("no device")
        if device is None and kind is None:
            return [{"name": "Fake Mic", "hostapi": 0, "max_input_channels": 1, "max_output_channels": 0},
                    {"name": "Fake Out", "hostapi": 0, "max_input_channels": 0, "max_output_channels": 2}]
        return {"default_samplerate": float(SR), "max_input_channels": 1, "max_output_channels": 2}

    def query_hostapis():
        return [{"name": "Fake"}]

    def InputStream(**kw):
        s = FakeStream("in", kw["callback"], kw["channels"], kw["samplerate"], producer_factory())
        m.streams.append(s)
        return s

    def OutputStream(**kw):
        s = FakeStream("out", kw["callback"], kw["channels"], kw["samplerate"])
        m.streams.append(s)
        return s
    m.query_devices, m.query_hostapis = query_devices, query_hostapis
    m.InputStream, m.OutputStream = InputStream, OutputStream
    return m


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestGui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from flute_coach.ui.theme import apply_theme
        apply_theme(cls.app)

    def tearDown(self):
        sys.modules.pop("sounddevice", None)

    def _window(self, fake):
        sys.modules["sounddevice"] = fake
        from flute_coach.ui.main_window import MainWindow
        w = MainWindow()
        w.show()
        self.warnings = []
        w._warn = lambda title, text: self.warnings.append((title, text))
        return w

    def _pump(self, secs, until=None):
        end = time.time() + secs
        while time.time() < end:
            self.app.processEvents()
            if until and until():
                return True
            time.sleep(0.01)
        return until() if until else True

    def test_error_paths_do_not_crash(self):
        w = self._window(make_fake_sd(lambda: None, fail=True))
        w.listen_btn.setChecked(True)
        self.assertFalse(w.listen_btn.isChecked())
        w.tabla_btn.setChecked(True)
        self.assertFalse(w.tabla_btn.isChecked())
        w._start_exercise()
        self.assertIsNone(w.session)
        self.assertGreaterEqual(len(self.warnings), 3)
        w.close()

    def test_widgets_paint_and_controls_work(self):
        w = self._window(make_fake_sd(lambda: None))
        self.assertGreaterEqual(w.in_combo.count(), 2)
        # default is Indian notation, lanes are Sa Re Ga Ma Pa Dha Ni Sa'
        self.assertEqual(w.tuning.mode, "sargam")
        lanes = [(ln.base, ln.octave) for ln in w.highway._lanes]
        self.assertEqual(lanes, [("Sa", 0), ("Re", 0), ("Ga", 0), ("Ma", 0), ("Pa", 0),
                                 ("Dha", 0), ("Ni", 0), ("Sa", 1)])
        w.tuner.set_reading("Dha", 12.0, 443.0, -30.0)
        w.tuner.set_reading("Re\u266d", -70.0, 415.0, -10.0)       # beyond +-50 must not break
        for _ in range(5):
            w.tuner.tick()
        w.grab()
        w.tuner.clear()
        w.grab()
        w.mode_combo.setCurrentIndex(1)                        # western
        self.assertEqual(w.tuning.mode, "western")
        self.assertEqual([ln.base for ln in w.highway._lanes][:3], ["A#4", "C5", "D5"])
        w.mode_combo.setCurrentIndex(0)
        w.tonic_combo.setCurrentIndex(w.tonic_combo.findText("D4"))
        w.a4_spin.setValue(442.0)
        self.assertEqual(w.tuning.mode, "sargam")
        self.assertAlmostEqual(w.tabla._tonic_hz, w.tuning.tonic_hz)
        self.assertAlmostEqual(w.highway._lanes[0].freq, w.tuning.tonic_hz)
        seen = 0
        for c in range(w.cat_combo.count()):
            w.cat_combo.setCurrentIndex(c)
            for i in range(w.ex_combo.count()):
                w.ex_combo.setCurrentIndex(i)
                w.grab()
                seen += 1
        self.assertEqual(seen, len(w.library))
        w.cat_combo.setCurrentIndex(0)
        for t in range(w.taal_combo.count()):
            w.taal_combo.setCurrentIndex(t)
        w.bpm_slider.setValue(120)
        self.assertEqual(w.bpm_spin.value(), 120)
        self.assertEqual(w.bpm_label.text(), "120")
        self.assertEqual(w.tabla.bpm, 120.0)
        w.vol_slider.setValue(10)
        self.assertAlmostEqual(w.tabla._volume, 0.1)
        w.close()

    def _tone_factory(self, freq):
        state = {"phase": 0.0}

        def factory():
            def prod(block):
                t = (np.arange(block) + state["phase"]) / SR
                state["phase"] += block
                return (0.2 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
            return prod
        return factory

    def test_tuner_follows_live_mic_western(self):
        w = self._window(make_fake_sd(self._tone_factory(440.0 * 2 ** (10 / 1200))))
        w.mode_combo.setCurrentIndex(1)
        w.listen_btn.setChecked(True)
        self.assertTrue(w.listen_btn.isChecked())
        ok = self._pump(3.0, until=lambda: w.tuner._name == "A4" and w.tuner._cents is not None)
        self.assertTrue(ok)
        self.assertAlmostEqual(w.tuner._cents, 10.0, delta=3.0)
        w.listen_btn.setChecked(False)
        self.assertFalse(w.mic.running)
        w.close()

    def test_tuner_shows_sargam_names(self):
        from flute_coach.tuning import Tuning, name_to_midi
        for semis, name in ((0, "Sa"), (7, "Pa"), (12, "Sa'"), (-5, "Pa,")):
            f = Tuning("sargam", name_to_midi("A#4"), 440.0).target_freq(semis) * 2 ** (6 / 1200)
            w = self._window(make_fake_sd(self._tone_factory(f)))
            w.listen_btn.setChecked(True)
            from flute_coach.notation import display_name
            shown = display_name(name)
            ok = self._pump(3.0, until=lambda: w.tuner._name == shown and w.tuner._cents is not None)
            self.assertTrue(ok, (semis, shown, w.tuner._name))
            self.assertNotIn(",", w.tuner._name)
            self.assertAlmostEqual(w.tuner._cents, 6.0, delta=3.0)
            self.assertIsNotNone(w.highway._cursor_target)
            w.close()
            sys.modules.pop("sounddevice", None)

    def test_full_exercise_in_real_time(self):
        holder = {}

        def factory():
            phase = {"p": 0.0}

            def prod(block):
                win = holder["w"]
                s = win.session
                t = win.tabla
                out = np.zeros(block, dtype=np.float32)
                if s is None or not t.running:
                    return out
                now = t.beat_now()
                bpm = t.bpm
                for j in range(block):
                    beat = now - (block - j) / SR * bpm / 60.0
                    for slot in s.slots:
                        if slot.semitone is not None and slot.start + 0.03 <= beat < slot.end - 0.05:
                            phase["p"] += 2 * np.pi * slot.target_hz / SR
                            out[j] = 0.2 * (math.sin(phase["p"]) + 0.4 * math.sin(2 * phase["p"]))
                            break
                return out
            return prod
        w = self._window(make_fake_sd(factory))
        holder["w"] = w
        w.bpm_spin.setValue(200)
        w.ex_combo.setCurrentIndex(2)             # scale, 1 beat per note
        w._start_exercise()
        self.assertIsNotNone(w.session)
        self.assertTrue(w.listen_btn.isChecked() and w.tabla_btn.isChecked())
        self.assertFalse(w.start_btn.isEnabled())
        self.assertTrue(w.stop_btn.isEnabled())
        session = w.session
        ok = self._pump(25.0, until=lambda: w.session is None)
        self.assertTrue(ok, "exercise did not finish")
        text = w.feedback.toPlainText()
        self.assertIn("Finished.", text)
        self.assertGreaterEqual(w.highway._streak, 1)
        self.assertIsNotNone(w.highway._accuracy)
        sm = session.summary()
        self.assertEqual(sm.total, 15)
        self.assertGreaterEqual(sm.hits, 13, text)
        self.assertTrue(w.start_btn.isEnabled())
        w.grab()
        w.close()
        for s in sys.modules["sounddevice"].streams:
            self.assertTrue(s.closed)

    def test_practice_type_picker_and_raga_lanes(self):
        w = self._window(make_fake_sd(lambda: None))
        cats = [w.cat_combo.itemText(i) for i in range(w.cat_combo.count())]
        self.assertEqual(cats, ["Warm-ups", "First phrases", "Raga scales", "Songs", "Alankara"])
        self.assertEqual(w.ex_combo.count(), 5)
        w.cat_combo.setCurrentText("First phrases")
        self.assertEqual(w.ex_combo.itemText(0), "First melody: Sa Re Ga Re ...")
        w.cat_combo.setCurrentText("Raga scales")
        w.ex_combo.setCurrentIndex(1)                           # Yaman
        self.assertIn("Yaman", w.ex_combo.currentText())
        lanes = [(ln.base, ln.octave) for ln in w.highway._lanes]
        self.assertIn(("MA", 0), lanes)                         # tivra Ma lane
        self.assertIn(("Ni", -1), lanes)                        # lower Ni lane
        semis = [ln.semitone for ln in w.highway._lanes]
        self.assertEqual(semis, sorted(semis))                  # lanes run low to high
        w.grab()
        w.cat_combo.setCurrentText("Songs")
        w.ex_combo.setCurrentIndex(w.ex_combo.findText("Happy Birthday"))
        lanes = [(ln.base, ln.octave) for ln in w.highway._lanes]
        self.assertIn(("ni", 0), lanes)                         # komal Ni
        w.grab()
        w.close()

    def test_song_in_real_time(self):
        holder = {}

        def factory():
            phase = {"p": 0.0}

            def prod(block):
                win = holder["w"]
                s = win.session
                t = win.tabla
                out = np.zeros(block, dtype=np.float32)
                if s is None or not t.running:
                    return out
                now, bpm = t.beat_now(), t.bpm
                for j in range(block):
                    beat = now - (block - j) / SR * bpm / 60.0
                    for slot in s.slots:
                        if slot.semitone is not None and slot.start + 0.04 <= beat < slot.end - 0.06:
                            phase["p"] += 2 * np.pi * slot.target_hz / SR
                            out[j] = 0.2 * (math.sin(phase["p"]) + 0.4 * math.sin(2 * phase["p"]))
                            break
                return out
            return prod
        w = self._window(make_fake_sd(factory))
        holder["w"] = w
        w.cat_combo.setCurrentText("Songs")
        w.ex_combo.setCurrentIndex(w.ex_combo.findText("Hot Cross Buns"))
        w.bpm_spin.setValue(150)
        w._start_exercise()
        session = w.session
        self.assertIsNotNone(session)
        self.assertTrue(self._pump(30.0, until=lambda: w.session is None))
        sm = session.summary()
        self.assertEqual(sm.total, 17)
        self.assertGreaterEqual(sm.hits, 15, w.feedback.toPlainText())
        w.close()

    def test_hold_bar_and_air_meter_render(self):
        w = self._window(make_fake_sd(lambda: None))
        w.highway.set_state(True, 1.0, [None] * 15, "Play Sa", 0)
        w.highway.set_hold((0, 0.9))
        w.highway.set_hold((0, 0.5))
        w.highway.set_hold((0, 0.1))
        w.highway.set_hold(None)
        w.tuner.set_reading("Sa", 0.0, 261.6, -22.0)
        w.tuner.tick()
        w.grab()
        w.tuner.set_reading("Sa", 0.0, 261.6, -4.0)
        w.grab()
        w.close()

    def test_fingering_follows_notes_and_animates(self):
        w = self._window(make_fake_sd(lambda: None))
        w.fingering.set_note("Sa", "Sa")
        self.assertEqual(w.fingering._targets, [1.0, 1.0, 1.0, 0.0, 0.0, 0.0])
        for _ in range(30):
            w.fingering.tick()
        self.assertEqual(w.fingering._shown, [1.0, 1.0, 1.0, 0.0, 0.0, 0.0])
        w.fingering.set_note("Ma", "Ma")            # half-hole note keeps the last picture
        self.assertEqual(w.fingering._targets, [1.0, 1.0, 1.0, 0.0, 0.0, 0.0])
        w.fingering.set_note("Pa", "Pa")
        w.fingering.tick()
        self.assertLess(w.fingering._shown[0], 1.0)  # still moving toward covered
        w.mouth_right.setChecked(True)
        w.fingering.set_note("MA", "MA")
        for _ in range(3):
            w.fingering.tick()
        w.grab()
        self.assertEqual(w.fingering.swara, "MA")
        w.fingering.set_note("Sa'", None)           # upper octave: name shows, picture stays
        self.assertEqual(w.fingering.name, "Sa'")
        self.assertIn("No picture", w.fingering._caption())
        w.close()

    def test_free_play_runs_without_tabla(self):
        w = self._window(make_fake_sd(lambda: None))
        self.assertIn("Free play", w.listen_btn.text())
        w.listen_btn.setChecked(True)
        self.assertTrue(w.mic.running)
        self.assertFalse(w.tabla.running)
        w.listen_btn.setChecked(False)
        self.assertFalse(w.mic.running)
        w.close()

    def test_settings_hold_devices_and_gate(self):
        w = self._window(make_fake_sd(lambda: None))
        self.assertGreaterEqual(w.settings.in_combo.count(), 2)
        self.assertIs(w.in_combo, w.settings.in_combo)
        w.settings.gate_slider.setValue(-35)
        self.assertEqual(w.mic.gate_db, -35.0)
        w.settings.a4_spin.setValue(442.0)
        self.assertAlmostEqual(w.tuning.a4, 442.0)
        w.close()

    def test_alankara_controls(self):
        w = self._window(make_fake_sd(lambda: None))
        w.cat_combo.setCurrentText("Alankara")
        self.assertEqual(w.ex_combo.count(), 1)
        from flute_coach.exercises.alankara import GROUP_SIZES
        w.alank_size.setCurrentIndex(GROUP_SIZES.index(5))
        four = len(w._current_exercise().notes)
        w.alank_size.setCurrentIndex(GROUP_SIZES.index(3))
        self.assertNotEqual(len(w._current_exercise().notes), four)
        w.alank_pattern.setCurrentText("Up only")
        self.assertIsNone(w._alank_error)
        w.alank_pattern.setCurrentText("Build my own...")
        w.alank_text.setText("Do Re Mi")
        self.assertIsNotNone(w._alank_error)
        self.assertIn("Check the pattern", w.ex_desc.text())
        w._start_exercise()
        self.assertIsNone(w.session)
        self.assertTrue(any(t == "Alankara" for t, _ in self.warnings))
        w.alank_text.setText("Sa Re Ga Re Sa")
        self.assertIsNone(w._alank_error)
        w.close()

    def test_stop_exercise_midway(self):
        w = self._window(make_fake_sd(lambda: (lambda block: np.zeros(block, dtype=np.float32))))
        w.bpm_spin.setValue(120)
        w._start_exercise()
        self.assertIsNotNone(w.session)
        self._pump(1.0)
        w.stop_btn.click()
        self.assertIsNone(w.session)
        self.assertIn("Stopped.", w.feedback.toPlainText())
        self.assertTrue(w.mode_combo.isEnabled())
        w.close()

    def test_silent_player_all_missed_in_real_time(self):
        w = self._window(make_fake_sd(lambda: (lambda block: np.zeros(block, dtype=np.float32))))
        w.bpm_spin.setValue(240)
        w.ex_combo.setCurrentIndex(4)             # arpeggio
        w._start_exercise()
        session = w.session
        self.assertTrue(self._pump(25.0, until=lambda: w.session is None))
        self.assertEqual(session.summary().missed, session.summary().total)
        w.close()


if __name__ == "__main__":
    unittest.main()
