"""Tabla playback with a sample-accurate beat clock.

The output stream callback is the single source of truth for time: the beat
position is derived from how many samples have been handed to the sound card,
so exercises stay locked to the audio even if the GUI stutters.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

import numpy as np

from ..audio.devices import AudioError, get_sounddevice
from .synth import DEFAULT_TAAL, TAALS, BolBank, render_cycle


class TablaPlayer:
    def __init__(self, samplerate: Optional[float] = None, device: Optional[int] = None):
        self._device = device
        self._sr = float(samplerate) if samplerate else None
        self._stream = None
        self._lock = threading.Lock()
        self._pending = None            # (buf, cycle_beats, bpm, reset)
        self._taal_name = DEFAULT_TAAL
        self._bpm = 80.0
        self._tonic_hz = 523.25
        self._volume = 0.4
        self._muted = False
        self._gain_prev = 0.0
        self.extra_offset_s = 0.0       # user latency trim
        self.output_latency_s = 0.0

        self._buf = np.zeros(1, dtype=np.float32)
        self._cycle_beats = 1
        self._cb_bpm = self._bpm
        self._pos = 0
        self._cycles = 0
        self._pub = (0.0, time.perf_counter(), self._bpm)   # beat at last callback start
        self._prepared = False
        if self._sr:
            self._prepare()

    # ----- configuration (main thread) -----
    @property
    def bpm(self) -> float:
        return self._bpm

    @property
    def running(self) -> bool:
        return self._stream is not None

    @property
    def cycle_beats(self) -> int:
        return len(TAALS[self._taal_name].bols)

    @property
    def taal_name(self) -> str:
        return self._taal_name

    def _render(self):
        taal = TAALS[self._taal_name]
        bank = BolBank(self._sr, self._tonic_hz)
        return render_cycle(taal, bank, self._bpm), len(taal.bols)

    def _prepare(self) -> None:
        buf, nb = self._render()
        self._buf, self._cycle_beats, self._cb_bpm = buf, nb, self._bpm
        self._pos, self._cycles = 0, 0
        with self._lock:
            self._pending = None            # anything queued was rendered for an old setup
        self._pub = (0.0, time.perf_counter(), self._bpm)
        self._prepared = True

    def _submit(self, reset: bool) -> None:
        if not self._prepared:
            return
        buf, nb = self._render()
        with self._lock:
            self._pending = (buf, nb, self._bpm, reset)

    def set_bpm(self, bpm: float) -> None:
        self._bpm = float(min(max(bpm, 20.0), 400.0))
        self._submit(reset=False)

    def set_taal(self, name: str) -> None:
        if name not in TAALS:
            raise ValueError(f"unknown taal {name!r}")
        self._taal_name = name
        self._submit(reset=True)

    def set_tonic(self, hz: float) -> None:
        self._tonic_hz = float(hz)
        self._submit(reset=False)

    def set_volume(self, v: float) -> None:
        self._volume = float(min(max(v, 0.0), 1.0))

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)

    # ----- clock -----
    def beat_now(self) -> float:
        """Beat position of the audio being generated right now."""
        beat0, t0, bpm = self._pub
        dt = max(0.0, time.perf_counter() - t0)
        return beat0 + min(dt, 0.5) * bpm / 60.0

    # ----- audio callback (audio thread) -----
    def _apply_pending(self) -> None:
        if not self._lock.acquire(False):
            return
        try:
            p, self._pending = self._pending, None
        finally:
            self._lock.release()
        if p is None:
            return
        buf, nb, bpm, reset = p
        if reset or nb != self._cycle_beats:
            self._pos, self._cycles = 0, 0
        else:
            frac = self._pos / max(1, self._buf.shape[0])
            self._pos = min(int(frac * buf.shape[0]), buf.shape[0] - 1)
        self._buf, self._cycle_beats, self._cb_bpm = buf, nb, bpm

    def _callback(self, outdata, frames, time_info=None, status=None) -> None:
        self._apply_pending()
        buf = self._buf
        n = buf.shape[0]
        pos = self._pos
        self._pub = ((self._cycles + pos / n) * self._cycle_beats, time.perf_counter(), self._cb_bpm)
        out = np.empty(frames, dtype=np.float32)
        filled = 0
        while filled < frames:
            take = min(frames - filled, n - pos)
            out[filled:filled + take] = buf[pos:pos + take]
            filled += take
            pos += take
            if pos >= n:
                pos = 0
                self._cycles += 1
        self._pos = pos
        target = 0.0 if self._muted else self._volume
        gain = np.linspace(self._gain_prev, target, frames, dtype=np.float32)
        self._gain_prev = target
        outdata[:] = (out * gain).reshape(-1, 1)

    # ----- stream control -----
    def start(self, device: Optional[int] = None) -> None:
        sd = get_sounddevice()
        self.stop()
        self._device = device
        try:
            info = sd.query_devices(self._device, "output")
            self._sr = float(info["default_samplerate"])
            channels = max(1, min(2, int(info["max_output_channels"])))
            self._prepare()
            self._gain_prev = 0.0
            self._stream = sd.OutputStream(
                samplerate=self._sr, device=self._device, channels=channels,
                dtype="float32", latency="high", callback=self._callback)
            self._stream.start()
            self.output_latency_s = float(self._stream.latency)
        except Exception as e:                        # noqa: BLE001
            self._stream = None
            raise AudioError(f"Could not open the audio output: {e}") from e

    def stop(self) -> None:
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:                         # noqa: BLE001
                pass
