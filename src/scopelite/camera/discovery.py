"""Camera and audio device discovery using PySide6 QtMultimedia and sounddevice."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtMultimedia import QMediaDevices

FALLBACK_RESOLUTIONS: list[tuple[int, int, int]] = [
    (1920, 1080, 30),
    (1280, 720, 30),
    (640, 480, 30),
    (640, 360, 30),
]


@dataclass(frozen=True)
class CameraInfo:
    """Metadata for a discovered UVC camera."""

    index: int
    name: str
    resolutions: list[tuple[int, int, int]]  # (width, height, fps)


@dataclass(frozen=True)
class AudioDeviceInfo:
    """Metadata for a discovered audio input device."""

    index: int
    name: str
    channels: int
    samplerate: int


def list_cameras() -> list[CameraInfo]:
    """Enumerate connected video input devices and their supported resolutions."""
    cameras: list[CameraInfo] = []
    for idx, dev in enumerate(QMediaDevices.videoInputs()):
        res_map: dict[tuple[int, int], int] = {}
        for fmt in dev.videoFormats():
            w = fmt.resolution().width()
            h = fmt.resolution().height()
            fps = max(1, round(fmt.maxFrameRate()))
            if w > 0 and h > 0:
                prev = res_map.get((w, h), 0)
                if fps > prev:
                    res_map[(w, h)] = fps

        if res_map:
            resolutions = sorted(
                [(w, h, fps) for (w, h), fps in res_map.items()],
                key=lambda item: (item[0] * item[1], item[2]),
                reverse=True,
            )
        else:
            resolutions = list(FALLBACK_RESOLUTIONS)

        cameras.append(CameraInfo(index=idx, name=dev.description(), resolutions=resolutions))
    return cameras


def list_audio_inputs() -> list[AudioDeviceInfo]:
    """Enumerate available audio input devices on the default Windows host API."""
    try:
        import sounddevice as sd
    except (ImportError, OSError):
        return []

    devices: list[AudioDeviceInfo] = []
    try:
        default_hostapi = sd.default.hostapi
        for idx, dev in enumerate(sd.query_devices()):
            if dev["max_input_channels"] > 0 and dev["hostapi"] == default_hostapi:
                devices.append(
                    AudioDeviceInfo(
                        index=idx,
                        name=str(dev["name"]),
                        channels=int(dev["max_input_channels"]),
                        samplerate=int(dev["default_samplerate"]),
                    )
                )
    except (RuntimeError, OSError, ValueError):
        return []
    return devices
