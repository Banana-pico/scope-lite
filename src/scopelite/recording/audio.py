"""Audio recording (sounddevice) and MP4 muxing (ffmpeg) for video capture."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np


class AudioRecorder:
    """Records microphone audio into a temporary 16-bit PCM WAV file."""

    def __init__(
        self,
        device_index: int | None = None,
        samplerate: int = 44100,
        channels: int = 1,
    ) -> None:
        self.device_index = device_index
        self.samplerate = samplerate
        self.channels = max(1, min(2, channels))
        self._lock = threading.Lock()
        self._stream = None
        self._wave_file: wave.Wave_write | None = None
        self._temp_path: Path | None = None
        self._recording = False

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self) -> Path:
        """Begin recording audio to a temporary WAV file."""
        import sounddevice as sd

        with self._lock:
            if self._recording:
                assert self._temp_path is not None
                return self._temp_path

            fd, tmp_name = tempfile.mkstemp(prefix="scopelite_audio_", suffix=".wav")
            # Close OS fd immediately so wave.open can open it cleanly on Windows
            import os

            os.close(fd)
            self._temp_path = Path(tmp_name)

            wf = wave.open(str(self._temp_path), "wb")  # noqa: SIM115
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)  # int16
            wf.setframerate(self.samplerate)
            self._wave_file = wf

            def _callback(indata: np.ndarray, frames: int, time_info, status) -> None:
                with self._lock:
                    if self._wave_file is not None and self._recording:
                        self._wave_file.writeframes(indata.tobytes())

            try:
                self._stream = sd.InputStream(
                    device=self.device_index,
                    samplerate=self.samplerate,
                    channels=self.channels,
                    dtype="int16",
                    callback=_callback,
                )
                self._recording = True
                self._stream.start()
            except Exception:
                self._recording = False
                if self._stream is not None:
                    self._stream.close()
                    self._stream = None
                wf.close()
                self._wave_file = None
                if self._temp_path.exists():
                    self._temp_path.unlink(missing_ok=True)
                self._temp_path = None
                raise

            return self._temp_path

    def stop(self) -> Path | None:
        """Stop recording and return the temporary WAV file path."""
        with self._lock:
            self._recording = False
            stream = self._stream
            self._stream = None
            wf = self._wave_file
            self._wave_file = None
            path = self._temp_path
            self._temp_path = None

        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()
        if wf is not None:
            wf.close()
        return path


def find_ffmpeg() -> str | None:
    """Return path to ffmpeg executable if available on PATH."""
    return shutil.which("ffmpeg")


def mux_video_audio(video_path: Path, audio_path: Path, output_path: Path) -> tuple[bool, str]:
    """Mux a silent MP4 video and WAV audio into a single MP4 via ffmpeg.

    Returns:
        (success, message)
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg が見つからないため、音声の合成をスキップしました。"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(output_path),
    ]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            creationflags=creationflags,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"ffmpeg 実行エラー: {exc}"

    if proc.returncode != 0 or not output_path.exists():
        return False, f"ffmpeg 音声合成に失敗しました (code={proc.returncode})"

    return True, "音声付き MP4 を保存しました。"
