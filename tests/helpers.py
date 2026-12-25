import numpy as np


def flute_tone(freq, sr, n, amps=(1, .45, .2, .08, .04), noise=0.0, seed=0,
               phase=0.0, level=0.2, vib_depth=0.0):
    """Synthetic flute-like tone: harmonic stack + optional breath noise/vibrato."""
    t = np.arange(n) / sr
    inst = freq * (1 + vib_depth * np.sin(2 * np.pi * 5 * t))
    ph = 2 * np.pi * np.cumsum(inst) / sr + phase
    x = sum(a * np.sin(k * ph) for k, a in enumerate(amps, 1))
    x = x / np.max(np.abs(x)) * level
    if noise:
        x = x + noise * level * np.random.default_rng(seed).standard_normal(n)
    return x.astype(np.float32)
