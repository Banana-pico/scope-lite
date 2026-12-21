"""Offline synthesized camera shutter sound (Windows winsound, zero external files)."""

from __future__ import annotations

import io
import math
import struct
import wave
from functools import lru_cache


@lru_cache(maxsize=1)
def build_shutter_wav_bytes(samplerate: int = 22050) -> bytes:
    """Synthesize a crisp ~65ms two-pulse mechanical shutter click as WAV bytes."""
    duration = 0.065
    n_samples = int(samplerate * duration)
    samples = bytearray()

    for i in range(n_samples):
        t = i / samplerate
        # Two short clicks (curtain open + close) with fast exponential decay
        env1 = math.exp(-t * 140.0)
        t2 = max(0.0, t - 0.022)
        env2 = math.exp(-t2 * 180.0) if t >= 0.022 else 0.0
        tone = (
            0.55 * math.sin(2.0 * math.pi * 1650.0 * t)
            + 0.30 * math.sin(2.0 * math.pi * 3200.0 * t)
            + 0.15 * math.sin(2.0 * math.pi * 680.0 * t)
        )
        val = max(-1.0, min(1.0, tone * (env1 * 0.7 + env2 * 0.5)))
        samples.extend(struct.pack("<h", int(val * 24000)))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(samplerate)
        wf.writeframes(bytes(samples))
    return buf.getvalue()


def play_shutter_sound() -> None:
    """Play the synthesized shutter click asynchronously without blocking the UI."""
    try:
        import winsound

        winsound.PlaySound(
            build_shutter_wav_bytes(),
            winsound.SND_MEMORY | winsound.SND_ASYNC,
        )
    except (ImportError, RuntimeError, OSError):
        pass
