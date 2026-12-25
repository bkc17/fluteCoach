"""Microphone capture + analysis thread.

The audio callback only copies samples into a queue (cheap, real-time safe).
A worker thread runs the pitch analysis and calls `on_frame(Frame)`.
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Optional

import numpy as np

from .devices import AudioError, get_sounddevice
from .pitch import PitchResult, YinPitchDetector, rms_dbfs
from .types import Frame

_STOP = object()


class AudioInput:
    def __init__(self, on_frame: Callable[[Frame], None], clock=None,
                 device: Optional[int] = None, samplerate: Optional[float] = None,
                 hop: int = 1024, fmin: float = 120.0, fmax: float = 2300.0):
        self.on_frame = on_frame
        self.clock = clock               # object with .running .beat_now() .bpm .output_latency_s .extra_offset_s
        self.device = device
        self.hop = int(hop)
        self.fmin, self.fmax = fmin, fmax
        self._sr = float(samplerate) if samplerate else None
        self._det: Optional[YinPitchDetector] = None
        self._buf = np.zeros(0, dtype=np.float32)
        self._since = 0
        self._in_latency = 0.0
        self._q: "queue.Queue" = queue.Queue(maxsize=64)
        self._thread: Optional[threading.Thread] = None
        self._stream = None
        self.gate_db = -50.0          # noise gate: quieter input counts as silence
        if self._sr:
            self._configure(self._sr)

    @property
    def running(self) -> bool:
        return self._stream is not None

    def _configure(self, sr: float) -> None:
        self._sr = float(sr)
        self._det = YinPitchDetector(self._sr, self.fmin, self.fmax)
        self._buf = np.zeros(self._det.frame_size, dtype=np.float32)
        self._since = 0
        self._filled = 0

    # ----- analysis (worker thread; also callable directly in tests) -----
    def process_block(self, block: np.ndarray) -> Optional[Frame]:
        det = self._det
        n = block.shape[0]
        if n >= det.frame_size:
            self._buf = np.array(block[-det.frame_size:], dtype=np.float32)
        else:
            self._buf = np.concatenate((self._buf[n:], block.astype(np.float32, copy=False)))
        self._filled = min(det.frame_size, self._filled + n)
        self._since += n
        if self._filled < det.frame_size or self._since < self.hop:
            return None
        self._since = 0
        level = rms_dbfs(self._buf)
        if level < self.gate_db:
            res = PitchResult(None, 0.0)      # below the gate: no pitch, no notes
        else:
            res = det.detect(self._buf)
        beat = None
        c = self.clock
        if c is not None and c.running:
            delay = det.frame_size / 2.0 / self._sr + self._in_latency \
                + c.output_latency_s + c.extra_offset_s
            beat = c.beat_now() - c.bpm / 60.0 * delay
        return Frame(time.perf_counter(), beat, res.freq, res.clarity, level)

    def _run(self) -> None:
        while True:
            item = self._q.get()
            if item is _STOP:
                return
            try:
                frame = self.process_block(item)
                if frame is not None:
                    self.on_frame(frame)
            except Exception:               # noqa: BLE001  never kill the worker
                import traceback
                traceback.print_exc()

    def _callback(self, indata, frames, time_info, status) -> None:
        try:
            self._q.put_nowait(indata[:, 0].copy())
        except queue.Full:
            pass

    # ----- control -----
    def start(self, device: Optional[int] = None) -> None:
        sd = get_sounddevice()
        self.stop()
        self.device = device
        try:
            info = sd.query_devices(self.device, "input")
            self._configure(float(info["default_samplerate"]))
            self._q = queue.Queue(maxsize=64)
            self._stream = sd.InputStream(
                samplerate=self._sr, device=self.device, channels=1,
                dtype="float32", latency="low", callback=self._callback)
            self._in_latency = float(self._stream.latency)
            self._thread = threading.Thread(target=self._run, name="pitch-analysis", daemon=True)
            self._thread.start()
            self._stream.start()
        except Exception as e:              # noqa: BLE001
            self.stop()
            raise AudioError(f"Could not open the microphone: {e}") from e

    def stop(self) -> None:
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:               # noqa: BLE001
                pass
        t, self._thread = self._thread, None
        if t is not None:
            try:
                self._q.put(_STOP, timeout=0.5)
            except queue.Full:
                pass
            t.join(timeout=2.0)
