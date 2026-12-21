"""MP4 video recorder using OpenCV VideoWriter with Unicode-safe output and optional audio."""

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from scopelite.recording.audio import AudioRecorder, mux_video_audio
from scopelite.recording.snapshot import generate_timestamp_path


@dataclass
class RecordingResult:
    """Summary returned when a video recording stops."""

    output_path: Path
    frame_count: int
    duration_sec: float
    audio_muxed: bool = False
    warning: str = ""


class VideoRecorder:
    """Thread-safe MP4 video recorder with optional synchronized microphone audio."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._writer: cv2.VideoWriter | None = None
        self._temp_video_path: Path | None = None
        self._final_path: Path | None = None
        self._frame_size: tuple[int, int] = (0, 0)
        self._start_time: float = 0.0
        self._frame_count: int = 0
        self._audio_recorder: AudioRecorder | None = None
        self._audio_warning: str = ""

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._writer is not None

    @property
    def elapsed_seconds(self) -> float:
        with self._lock:
            if self._writer is None:
                return 0.0
            return max(0.0, time.monotonic() - self._start_time)

    def start(
        self,
        save_dir: Path,
        width: int,
        height: int,
        fps: float = 30.0,
        record_audio: bool = False,
        audio_device_index: int | None = None,
        audio_samplerate: int = 44100,
        audio_channels: int = 1,
    ) -> Path:
        """Start recording video (and optionally audio) to a temporary file."""
        with self._lock:
            if self._writer is not None:
                assert self._final_path is not None
                return self._final_path

            save_dir.mkdir(parents=True, exist_ok=True)
            final_path = generate_timestamp_path(save_dir, "mp4")

            fd, tmp_name = tempfile.mkstemp(prefix="scopelite_video_", suffix=".mp4")
            os.close(fd)
            temp_video_path = Path(tmp_name)

            safe_fps = fps if fps and 1.0 <= fps <= 120.0 else 30.0
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(temp_video_path), fourcc, safe_fps, (width, height))
            if not writer.isOpened():
                writer.release()
                temp_video_path.unlink(missing_ok=True)
                raise RuntimeError("動画エンコーダ (mp4v) の初期化に失敗しました。")

            self._audio_warning = ""
            audio_rec: AudioRecorder | None = None
            if record_audio:
                try:
                    audio_rec = AudioRecorder(
                        device_index=audio_device_index,
                        samplerate=audio_samplerate,
                        channels=audio_channels,
                    )
                    audio_rec.start()
                except Exception as exc:  # noqa: BLE001
                    audio_rec = None
                    self._audio_warning = f"マイク録音の開始に失敗したため映像のみで録画しました: {exc}"

            self._writer = writer
            self._temp_video_path = temp_video_path
            self._final_path = final_path
            self._frame_size = (width, height)
            self._start_time = time.monotonic()
            self._frame_count = 0
            self._audio_recorder = audio_rec
            return final_path

    def write_frame(self, frame: np.ndarray) -> None:
        """Append a BGR frame to the active recording."""
        with self._lock:
            if self._writer is None:
                return
            target_w, target_h = self._frame_size
            h, w = frame.shape[:2]
            if (w, h) != (target_w, target_h):
                frame = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
            self._writer.write(frame)
            self._frame_count += 1

    def stop(self) -> RecordingResult | None:
        """Finalize recording, mux audio if enabled, and move to final_path."""
        with self._lock:
            if self._writer is None:
                return None
            writer = self._writer
            temp_video = self._temp_video_path
            final_path = self._final_path
            frame_count = self._frame_count
            duration = max(0.0, time.monotonic() - self._start_time)
            audio_rec = self._audio_recorder
            warning = self._audio_warning

            self._writer = None
            self._temp_video_path = None
            self._final_path = None
            self._audio_recorder = None
            self._audio_warning = ""

        writer.release()
        temp_audio: Path | None = audio_rec.stop() if audio_rec is not None else None

        assert temp_video is not None and final_path is not None
        audio_muxed = False

        try:
            if temp_audio is not None and temp_audio.exists():
                ok, msg = mux_video_audio(temp_video, temp_audio, final_path)
                if ok:
                    audio_muxed = True
                else:
                    # Fallback: save silent MP4 and keep WAV beside it
                    shutil.move(str(temp_video), str(final_path))
                    wav_fallback = final_path.with_suffix(".wav")
                    shutil.move(str(temp_audio), str(wav_fallback))
                    warning = f"{msg}（音声は {wav_fallback.name} として別途保存しました）"
            else:
                shutil.move(str(temp_video), str(final_path))
        finally:
            if temp_video.exists():
                temp_video.unlink(missing_ok=True)
            if temp_audio is not None and temp_audio.exists():
                temp_audio.unlink(missing_ok=True)

        return RecordingResult(
            output_path=final_path,
            frame_count=frame_count,
            duration_sec=duration,
            audio_muxed=audio_muxed,
            warning=warning,
        )
