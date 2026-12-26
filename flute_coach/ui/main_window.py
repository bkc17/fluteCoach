"""Main window: top bar, note highway, one scrollable right-hand panel."""
from __future__ import annotations

import html
import math
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QSizePolicy, QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from ..audio.devices import AudioError
from ..audio.engine import AudioInput
from ..audio.types import Frame
from ..exercises.alankara import ALANKARA, CUSTOM, GROUP_SIZES, PATTERNS, PYRAMID, build_alankara
from ..exercises.library import CATEGORIES, MAJOR, build_library
from ..exercises.session import COUNT_IN, ExerciseSession
from ..feedback.rules import FLAT, HIT, MISSED, SHARP, WRONG, Thresholds, format_result
from ..notation import display_name, sa_label
from ..tabla.player import TablaPlayer
from ..tabla.synth import DEFAULT_TAAL, TAALS
from ..tuning import SARGAM, WESTERN, Tuning, cents_between, midi_to_name, name_to_midi
from . import theme
from .cards import labelled, make_card
from .fingering_widget import FingeringWidget
from .lanes import lane_position, pretty_swara, split_octave
from .settings_dialog import SettingsDialog
from .taal_ring import TaalRingWidget
from .widgets import HighwayWidget, HwItem, LaneInfo, TunerWidget

FMIN, FMAX = 120.0, 2300.0
COUNT_IN_BEATS = 4.0
VERDICT_HTML = {HIT: theme.GOOD, SHARP: theme.WARN, FLAT: theme.WARN, WRONG: theme.BAD, MISSED: theme.MUTED}
DEFAULT_SA = "A#4"
BAR_H = 40          # every control in the top bar is this tall


class MainWindow(QMainWindow):
    frame_ready = Signal(object)          # emitted from the analysis thread

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Flute Coach")
        self.setMinimumSize(1100, 700)
        self.thresholds = Thresholds()
        self.tuning = Tuning(SARGAM, name_to_midi(DEFAULT_SA), 440.0)
        self.library = build_library() + [build_alankara()]
        self._alank_error: Optional[str] = None
        self._visible: list = []
        self.session: Optional[ExerciseSession] = None
        self._lane_freqs: List[float] = []
        self._lane_of = {}
        self._last_results: list = []
        self._disp_name = ""
        self._disp_cents: Optional[float] = None
        self._last_voiced = 0.0

        self.tabla = TablaPlayer()
        self.mic = AudioInput(self.frame_ready.emit, clock=self.tabla, fmin=FMIN, fmax=FMAX)
        self.frame_ready.connect(self._on_frame)
        self.settings = SettingsDialog(self, self.mic, self.tabla)
        # aliases so the rest of the window (and the tests) can use the same names
        self.in_combo = self.settings.in_combo
        self.out_combo = self.settings.out_combo
        self.a4_spin = self.settings.a4_spin
        self.offset_spin = self.settings.offset_spin
        self.gate_slider = self.settings.gate_slider

        self._build_ui()
        self.tabla.set_volume(self.vol_slider.value() / 100.0)
        self.tabla.set_bpm(self.bpm_spin.value())
        self._apply_tuning()
        self._update_pills()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(20, 14, 20, 20)
        page.setSpacing(14)

        # ---- top bar: title, key controls, free play, status, settings
        bar = QHBoxLayout()
        bar.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        t = QLabel("Flute Coach")
        t.setObjectName("appTitle")
        sub = QLabel("Listen. Play. Improve.")
        sub.setObjectName("appSub")
        titles.addWidget(t)
        titles.addWidget(sub)
        bar.addLayout(titles)
        bar.addStretch(1)

        self.mode_combo = QComboBox()
        self.mode_combo.setFixedHeight(BAR_H)
        self.mode_combo.setFixedWidth(120)
        self.mode_combo.addItem("Sargam", SARGAM)
        self.mode_combo.addItem("Western", WESTERN)
        bar.addWidget(labelled("Notation", self.mode_combo), 0, Qt.AlignBottom)

        self.tonic_combo = QComboBox()
        self.tonic_combo.setFixedHeight(BAR_H)
        self.tonic_combo.setFixedWidth(160)
        for m in range(55, 85):
            self.tonic_combo.addItem(sa_label(m, midi_to_name), m)
        self.tonic_combo.setCurrentIndex(self.tonic_combo.findData(name_to_midi(DEFAULT_SA)))
        bar.addWidget(labelled("Sa (key)", self.tonic_combo), 0, Qt.AlignBottom)

        self.listen_btn = QPushButton("Free play")
        self.listen_btn.setFixedHeight(BAR_H)
        self.listen_btn.setFixedWidth(150)
        self.listen_btn.setCheckable(True)
        self.listen_btn.setToolTip("Listen without the tabla. The tuner shows the swara you play.")
        bar.addWidget(self.listen_btn, 0, Qt.AlignBottom)

        self.mic_pill = QLabel()
        self.tabla_pill = QLabel()
        for pill in (self.mic_pill, self.tabla_pill):
            pill.setFixedHeight(BAR_H)
            pill.setFixedWidth(150)
            pill.setAlignment(Qt.AlignCenter)
            bar.addWidget(pill, 0, Qt.AlignBottom)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setFixedHeight(BAR_H)
        self.settings_btn.setFixedWidth(110)
        self.settings_btn.setToolTip("Microphone, output, A4, tabla sync, noise gate")
        self.settings_btn.clicked.connect(self.settings.exec)
        bar.addWidget(self.settings_btn, 0, Qt.AlignBottom)
        page.addLayout(bar)

        body = QHBoxLayout()
        body.setSpacing(16)
        page.addLayout(body, 1)

        # ---- left: highway + feedback
        left = QVBoxLayout()
        left.setSpacing(14)
        self.highway = HighwayWidget()
        self.highway.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.ring = TaalRingWidget()
        self.ring.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        views = QHBoxLayout()
        self.view_btns = []
        self.stack = QStackedWidget()
        for i, (title, widget) in enumerate((("Note highway", self.highway), ("Tala circle", self.ring))):
            self.stack.addWidget(widget)
            btn = QPushButton(title)
            btn.setCheckable(True)
            btn.setAutoExclusive(False)
            btn.setFixedSize(150, BAR_H)
            btn.setChecked(i == 0)
            btn.clicked.connect(lambda _=False, n=i: self._show_view(n))
            self.view_btns.append(btn)
            views.addWidget(btn)
        views.addStretch(1)
        left.addLayout(views)
        left.addWidget(self.stack, 1)
        fb_card, fb = make_card("Feedback")
        self.feedback = QPlainTextEdit()
        self.feedback.setReadOnly(True)
        self.feedback.setPlaceholderText("Your note-by-note feedback will appear here.")
        self.feedback.setFixedHeight(120)
        fb.addWidget(self.feedback)
        left.addWidget(fb_card)
        body.addLayout(left, 1)

        # ---- right: ONE scroll area for the whole panel
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFixedWidth(430)
        panel = QWidget()
        panel.setObjectName("root")
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 12, 0)
        pv.setSpacing(14)

        tuner_card, tl = make_card("Tuner")
        self.tuner = TunerWidget()
        tl.addWidget(self.tuner)
        pv.addWidget(tuner_card)

        fing_card, fl = make_card("Finger position (bansuri)")
        self.fingering = FingeringWidget()
        fl.addWidget(self.fingering)
        self.mouth_right = QCheckBox("Mouth-piece on the right (flute held to the left)")
        self.mouth_right.toggled.connect(self.fingering.set_mouth_right)
        fl.addWidget(self.mouth_right)
        pv.addWidget(fing_card)

        # Practice
        card, v = make_card("Practice")
        self.cat_combo = QComboBox()
        for cat in CATEGORIES + [ALANKARA]:
            if any(e.category == cat for e in self.library):
                self.cat_combo.addItem(cat)
        v.addWidget(labelled("Practice type", self.cat_combo))
        self.alank_box = QWidget()
        ab = QVBoxLayout(self.alank_box)
        ab.setContentsMargins(0, 0, 0, 0)
        ab.setSpacing(8)
        arow = QHBoxLayout()
        self.alank_size = QComboBox()
        for n in GROUP_SIZES:
            self.alank_size.addItem(f"{n} swaras", n)
        self.alank_size.setCurrentIndex(GROUP_SIZES.index(4))
        self.alank_pattern = QComboBox()
        for name in PATTERNS:
            self.alank_pattern.addItem(name)
        arow.addWidget(labelled("Group size", self.alank_size), 1)
        arow.addWidget(labelled("Pattern", self.alank_pattern), 2)
        ab.addLayout(arow)
        self.alank_text = QLineEdit()
        self.alank_text.setPlaceholderText("e.g. Sa Re Ga Re Sa")
        self.alank_text_box = labelled("Your pattern (sargam, Sa Re Ga ...)", self.alank_text)
        ab.addWidget(self.alank_text_box)
        v.addWidget(self.alank_box)
        self.ex_combo = QComboBox()
        v.addWidget(labelled("Exercise or song", self.ex_combo))
        self._fill_exercises()
        self.ex_desc = QLabel()
        self.ex_desc.setObjectName("muted")
        self.ex_desc.setWordWrap(True)
        v.addWidget(self.ex_desc)
        row = QHBoxLayout()
        self.start_btn = QPushButton("Start exercise")
        self.start_btn.setObjectName("primary")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setEnabled(False)
        row.addWidget(self.start_btn, 3)
        row.addWidget(self.stop_btn, 1)
        v.addLayout(row)
        pv.addWidget(card)

        # Tabla
        card, v = make_card("Tabla")
        self.taal_combo = QComboBox()
        for name in TAALS:
            self.taal_combo.addItem(name)
        self.taal_combo.setCurrentText(DEFAULT_TAAL)
        v.addWidget(labelled("Taal", self.taal_combo))
        row = QHBoxLayout()
        self.bpm_label = QLabel("80")
        self.bpm_label.setObjectName("bpm")
        unit = QLabel("BPM")
        unit.setObjectName("bpmUnit")
        unit.setAlignment(Qt.AlignBottom)
        row.addWidget(self.bpm_label)
        row.addWidget(unit)
        row.addStretch(1)
        self.bpm_spin = QSpinBox()
        self.bpm_spin.setRange(30, 240)
        self.bpm_spin.setValue(80)
        self.bpm_spin.setFixedWidth(80)
        row.addWidget(self.bpm_spin)
        v.addLayout(row)
        self.bpm_slider = QSlider(Qt.Horizontal)
        self.bpm_slider.setRange(30, 240)
        self.bpm_slider.setValue(80)
        v.addWidget(self.bpm_slider)
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(40)
        v.addWidget(labelled("Volume", self.vol_slider))
        self.tabla_sound = QCheckBox("Tabla sound on")
        self.tabla_sound.setChecked(True)
        v.addWidget(self.tabla_sound)
        self.tabla_btn = QPushButton("Play tabla")
        self.tabla_btn.setCheckable(True)
        v.addWidget(self.tabla_btn)
        pv.addWidget(card)
        pv.addStretch(1)

        scroll.setWidget(panel)
        body.addWidget(scroll)

        # ---- wiring
        self.mode_combo.currentIndexChanged.connect(self._apply_tuning)
        self.tonic_combo.currentIndexChanged.connect(self._apply_tuning)
        self.a4_spin.valueChanged.connect(self._apply_tuning)
        self.cat_combo.currentIndexChanged.connect(self._on_category)
        self.alank_size.currentIndexChanged.connect(self._on_alankara_change)
        self.alank_pattern.currentIndexChanged.connect(self._on_alankara_change)
        self.alank_text.textChanged.connect(self._on_alankara_change)
        self.alank_box.setVisible(False)
        self.alank_text_box.setVisible(False)
        self.ex_combo.currentIndexChanged.connect(self._refresh_exercise_view)
        self.listen_btn.toggled.connect(self._toggle_listen)
        self.tabla_btn.toggled.connect(self._toggle_tabla)
        self.tabla_sound.toggled.connect(lambda on: self.tabla.set_muted(not on))
        self.taal_combo.currentTextChanged.connect(self.tabla.set_taal)
        self.bpm_slider.valueChanged.connect(self.bpm_spin.setValue)
        self.bpm_spin.valueChanged.connect(self.bpm_slider.setValue)
        self.bpm_spin.valueChanged.connect(self._on_bpm)
        self.vol_slider.valueChanged.connect(lambda x: self.tabla.set_volume(x / 100.0))
        self.start_btn.clicked.connect(self._start_exercise)
        self.stop_btn.clicked.connect(self._stop_exercise)

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _set_checked(btn: QPushButton, value: bool) -> None:
        btn.blockSignals(True)
        btn.setChecked(value)
        btn.blockSignals(False)

    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def _set_pill(self, label: QLabel, on: bool, text: str) -> None:
        label.setObjectName("pillOn" if on else "pill")
        label.setText(("\u25cf  " if on else "\u25cb  ") + text)
        label.style().unpolish(label)
        label.style().polish(label)

    def _update_pills(self) -> None:
        self._set_pill(self.mic_pill, self.mic.running, "Mic on" if self.mic.running else "Mic off")
        self._set_pill(self.tabla_pill, self.tabla.running,
                       f"Tabla {int(self.tabla.bpm)} bpm" if self.tabla.running else "Tabla off")
        self.listen_btn.setText("Stop free play" if self.mic.running else "Free play")

    def _show_view(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.view_btns):
            btn.setChecked(i == index)

    def _on_bpm(self, bpm: int) -> None:
        self.bpm_label.setText(str(bpm))
        self.tabla.set_bpm(float(bpm))
        self._update_pills()

    def _heard_beat(self) -> float:
        t = self.tabla
        return t.beat_now() - t.bpm / 60.0 * (t.output_latency_s + t.extra_offset_s)

    def _swara_of(self, name: str) -> Optional[str]:
        """Sargam base name for the fingering table, lower octave only (e.g. 'Sa', 'MA')."""
        if self.tuning.mode != SARGAM:
            return None
        base, octv = split_octave(name)
        return base if octv == 0 else None

    def _apply_tuning(self) -> None:
        self.tuning = Tuning(self.mode_combo.currentData(), self.tonic_combo.currentData(),
                             self.a4_spin.value())
        self.fingering.set_note("", None)
        self.tabla.set_tonic(self.tuning.tonic_hz)
        self._refresh_exercise_view()

    def _fill_exercises(self) -> None:
        cat = self.cat_combo.currentText()
        self._visible = [e for e in self.library if e.category == cat]
        self.ex_combo.blockSignals(True)
        self.ex_combo.clear()
        for e in self._visible:
            self.ex_combo.addItem(e.title)
        self.ex_combo.setCurrentIndex(0)
        self.ex_combo.blockSignals(False)

    def _on_category(self) -> None:
        self.alank_box.setVisible(self.cat_combo.currentText() == ALANKARA)
        self._fill_exercises()
        self._on_alankara_change()

    def _on_alankara_change(self) -> None:
        self.alank_text_box.setVisible(self.alank_pattern.currentText() == CUSTOM)
        if self.cat_combo.currentText() == ALANKARA:
            self.ex_combo.setItemText(0, self._current_exercise().title)
        self._refresh_exercise_view()

    def _current_exercise(self):
        if self.cat_combo.currentText() == ALANKARA:
            try:
                ex = build_alankara(self.alank_size.currentData(), self.alank_pattern.currentText(),
                                    self.alank_text.text())
                self._alank_error = None
                return ex
            except ValueError as e:
                self._alank_error = str(e)
                return build_alankara(4, PYRAMID)
        self._alank_error = None
        return self._visible[max(0, self.ex_combo.currentIndex())]

    def _refresh_exercise_view(self) -> None:
        ex = self._current_exercise()
        if self._alank_error:
            self.ex_desc.setText("Check the pattern: " + self._alank_error)
        else:
            self.ex_desc.setText(ex.description)
        if self.session is not None:
            return
        semis = sorted(set(MAJOR) | {n.semitone for n in ex.notes if n.semitone is not None})
        self._lane_of = {s: i for i, s in enumerate(semis)}
        lanes = []
        for s in semis:
            base, octv = split_octave(self.tuning.degree_name(s))
            lanes.append(LaneInfo(base, octv, s, self.tuning.target_freq(s)))
        self._lane_freqs = [ln.freq for ln in lanes]
        items, beat = [], 0.0
        for n in ex.notes:
            if n.semitone is None:
                items.append(HwItem(None, beat, n.beats, ""))
            else:
                items.append(HwItem(self._lane_of[n.semitone], beat, n.beats,
                                    pretty_swara(split_octave(self.tuning.degree_name(n.semitone))[0])))
            beat += n.beats
        self.highway.set_exercise(lanes, items, COUNT_IN_BEATS)
        self.highway.set_score(0, None)
        self.highway.set_state(False, None, [], "")

    def _set_session_controls(self, active: bool) -> None:
        for w in (self.mode_combo, self.tonic_combo, self.taal_combo, self.cat_combo,
                  self.alank_size, self.alank_pattern, self.alank_text, self.ex_combo, self.start_btn):
            w.setEnabled(not active)
        self.stop_btn.setEnabled(active)

    # ----------------------------------------------------- audio on / off
    def _toggle_listen(self, on: bool) -> None:
        """Free play: microphone and tuner only. The tabla does not start."""
        if on:
            try:
                self.mic.start(self.in_combo.currentData())
            except AudioError as e:
                self._set_checked(self.listen_btn, False)
                self._warn("Microphone", str(e))
                return
        else:
            self._stop_exercise()
            self.mic.stop()
            self.tuner.clear()
            self.highway.set_pitch(None)
            self.fingering.set_note("", None)
        self._update_pills()

    def _toggle_tabla(self, on: bool) -> None:
        if on:
            try:
                self.tabla.start(self.out_combo.currentData())
            except AudioError as e:
                self._set_checked(self.tabla_btn, False)
                self._warn("Audio output", str(e))
                return
            self.tabla.set_muted(not self.tabla_sound.isChecked())
            self.tabla_btn.setText("Stop tabla")
        else:
            self._stop_exercise()
            self.tabla.stop()
            self.tabla_btn.setText("Play tabla")
        self._update_pills()

    # ---------------------------------------------------------- exercises
    def _start_exercise(self) -> None:
        if self.session is not None:
            return
        ex = self._current_exercise()
        if self._alank_error:
            self._warn("Alankara", "Check the pattern: " + self._alank_error)
            return
        lo, hi = ex.semitone_range()
        f_lo, f_hi = self.tuning.target_freq(lo), self.tuning.target_freq(hi)
        if f_lo < FMIN * 1.05 or f_hi > FMAX * 0.95:
            self._warn("Sa (key)", "This exercise would go outside the range the app can "
                                   "detect with this Sa. Choose a different key.")
            return
        try:
            if not self.mic.running:
                self.mic.start(self.in_combo.currentData())
                self._set_checked(self.listen_btn, True)
            if not self.tabla.running:
                self.tabla.start(self.out_combo.currentData())
                self._set_checked(self.tabla_btn, True)
                self.tabla_btn.setText("Stop tabla")
        except AudioError as e:
            self._warn("Audio", str(e))
            return
        self.tabla.set_muted(not self.tabla_sound.isChecked())
        start_beat = math.ceil(self.tabla.beat_now()) + 1
        self.session = ExerciseSession(ex, self.tuning, start_beat, self.thresholds, COUNT_IN_BEATS)
        self._last_results = []
        self.feedback.clear()
        self._log(theme.MUTED, f"{ex.title}: count-in of {int(COUNT_IN_BEATS)} beats, then play.")
        self.highway.set_score(0, None)
        self._set_session_controls(True)
        self._update_pills()

    def _stop_exercise(self) -> None:
        if self.session is not None:
            self.session.abort()
            self._finish_session(stopped=True)

    def _log(self, color: str, text: str) -> None:
        self.feedback.appendHtml(f'<span style="color:{color}">\u25cf</span>&nbsp; {html.escape(text)}')

    def _report(self, results) -> None:
        for r in results:
            self._log(VERDICT_HTML[r.verdict], format_result(r))
            self._last_results.append(r.verdict)
        if results:
            streak = 0
            for v in reversed(self._last_results):
                if v != HIT:
                    break
                streak += 1
            hits = sum(1 for v in self._last_results if v == HIT)
            self.highway.set_score(streak, 100.0 * hits / len(self._last_results))

    def _finish_session(self, stopped: bool = False) -> None:
        s = self.session
        if s is None:
            return
        self.session = None
        sm = s.summary()
        head = "Stopped." if stopped else "Finished."
        self.feedback.appendPlainText("")
        self.feedback.appendPlainText(
            f"{head} In tune: {sm.hits} of {sm.total} notes ({sm.percent:.0f}%). "
            f"Sharp {sm.sharp}, flat {sm.flat}, wrong note {sm.wrong}, not heard {sm.missed}.")
        self.highway.set_state(False, None, s.verdicts(),
                               f"{'Stopped' if stopped else 'Finished'}: {sm.hits} of {sm.total} in tune")
        self._set_session_controls(False)
        self._update_pills()

    # ----------------------------------------------------- live updates
    def _on_frame(self, frame: Frame) -> None:
        th = self.thresholds
        s = self.session
        voiced = frame.freq is not None and frame.clarity >= th.min_clarity and FMIN <= frame.freq <= FMAX
        if voiced:
            r = self.tuning.analyze(frame.freq)
            if r.name == self._disp_name and self._disp_cents is not None:
                self._disp_cents = 0.6 * self._disp_cents + 0.4 * r.cents
            else:
                self._disp_cents = r.cents
            self._disp_name = r.name
            self._last_voiced = frame.t
            self.tuner.set_reading(display_name(r.name), self._disp_cents, frame.freq, frame.level_db)
            if s is None:
                self.fingering.set_note(display_name(r.name), self._swara_of(r.name))

            quality = None
            lane_pos = lane_position(self._lane_freqs, frame.freq) if self._lane_freqs else None
            if s is not None and frame.beat is not None:
                idx = s.current_slot(frame.beat)
                if idx is not None and s.slots[idx].semitone is not None:
                    c = abs(cents_between(frame.freq, s.slots[idx].target_hz))
                    quality = "good" if c <= th.tolerance_cents else "ok" if c <= th.wrong_note_cents else "bad"
            elif s is None:
                a = abs(r.cents)
                quality = "good" if a <= 10 else "ok" if a <= 30 else "bad"
            self.highway.set_pitch(lane_pos, quality)
        else:
            if frame.t - self._last_voiced > 0.4:
                self._disp_name, self._disp_cents = "", None
                self.tuner.clear(frame.level_db)
            if frame.t - self._last_voiced > 0.12:
                self.highway.set_pitch(None)

        if s is not None:
            self._report(s.push(frame))
            if s.is_done:
                self._finish_session()

    def _tick(self) -> None:
        self._tick_ring()
        self.tuner.tick()
        self.fingering.tick()
        s = self.session
        if s is not None:
            beat = self._heard_beat()
            self._report(s.advance(beat))
            if s.is_done:
                self._finish_session()
            else:
                state = s.state(beat)
                target = None
                if state == COUNT_IN:
                    msg = "Get ready"
                else:
                    idx = s.current_slot(beat)
                    if idx is not None and s.slots[idx].semitone is not None:
                        label = s.slots[idx].label
                        self.fingering.set_note(display_name(label), self._swara_of(label))
                        target = self._lane_of.get(s.slots[idx].semitone)
                        msg = "Play " + pretty_swara(split_octave(label)[0])
                    else:
                        msg = "Rest: breathe"
                self.highway.set_state(True, beat - s.first_beat, s.verdicts(), msg, target)
                self.highway.set_hold(s.hold_progress(beat))
        else:
            self.highway.set_hold(None)
        self.highway.tick()

    def _tick_ring(self) -> None:
        """Light the beat that is being HEARD (same latency correction as scoring)."""
        beat = self._heard_beat() if self.tabla.running else None
        msg, s = "", self.session
        if s is not None and beat is not None:
            idx = s.current_slot(beat)
            if beat < s.first_beat:
                msg = "Get ready"
            elif idx is not None and s.slots[idx].semitone is not None:
                msg = "Play " + display_name(s.slots[idx].label)
            else:
                msg = "Rest: breathe"
        self.ring.set_state(self.tabla.taal_name, beat, msg)

    # --------------------------------------------------------------- close
    def closeEvent(self, event) -> None:                         # noqa: N802
        self.timer.stop()
        self.mic.stop()
        self.tabla.stop()
        event.accept()
