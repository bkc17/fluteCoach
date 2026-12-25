"""Audio device helpers. sounddevice is imported lazily so the rest of the
package can be imported (and tested) on machines without PortAudio."""
from __future__ import annotations

from typing import List, Tuple


class AudioError(RuntimeError):
    pass


def get_sounddevice():
    try:
        import sounddevice as sd            # noqa: WPS433
    except Exception as e:                  # ImportError or OSError (no PortAudio)
        raise AudioError(
            "The 'sounddevice' library (PortAudio) is not available. "
            "Install it with:  pip install sounddevice"
        ) from e
    return sd


def list_devices(kind: str) -> List[Tuple[int, str]]:
    """kind is 'input' or 'output'. Returns [(index, label), ...]."""
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    try:
        sd = get_sounddevice()
        apis = sd.query_hostapis()
        out = []
        for i, d in enumerate(sd.query_devices()):
            if d[key] > 0:
                out.append((i, f"{d['name']} [{apis[d['hostapi']]['name']}]"))
        return out
    except Exception:                       # noqa: BLE001
        return []
