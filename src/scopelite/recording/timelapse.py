"""Timelapse frame capture session with optional MP4 compilation on finish."""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np


@dataclass
class TimelapseResult:
    """Summary returned when a timelapse session ends."""

    output_dir: Path
    frame_count: int
    video_path: Path | None = None


class TimelapseSession:
    """Manages saving sequential timelapse images and optional MP4 output."""

    def __init__(self) -> None:
        self._active: bool = False
        self._output_dir: Path | None = None
        self._image_format: str = "png"
        self._jpg_quality: int = 95
        self._max_frames: int = 0
        self._make_video: bool = True
        self._frame_count: int = 0
        self._saved_paths: list[Path] = []

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def max_frames(self) -> int:
        return self._max_frames

    def start(
        self,
        save_dir: Path,
        image_format: str = "png",
        jpg_quality: int = 95,
        max_frames: int = 0,
        make_video: bool = True,
        now: datetime | None = None,
    ) -> Path:
        """Create a timestamped timelapse folder and begin session."""
        stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
        out_dir = save_dir / f"TL_{stamp}"
        out_dir.mkdir(parents=True, exist_ok=True)

        self._active = True
        self._output_dir = out_dir
        self._image_format = "jpg" if image_format.lower() == "jpg" else "png"
        self._jpg_quality = max(10, min(100, jpg_quality))
        self._max_frames = max(0, max_frames)
        self._make_video = make_video
        self._frame_count = 0
        self._saved_paths = []
        return out_dir

    def capture_frame(self, frame: np.ndarray) -> tuple[Path | None, bool]:
        """Save one timelapse frame.

        Returns:
            (saved_path, reached_limit)
        """
        if not self._active or self._output_dir is None:
            return None, False

        self._frame_count += 1
        ext = self._image_format
        path = self._output_dir / f"{self._frame_count:05d}.{ext}"
        params = [cv2.IMWRITE_JPEG_QUALITY, self._jpg_quality] if ext == "jpg" else []
        ok, encoded = cv2.imencode(f".{ext}", frame, params)
        if not ok:
            self._frame_count -= 1
            return None, False

        path.write_bytes(encoded.tobytes())
        self._saved_paths.append(path)
        reached_limit = self._max_frames > 0 and self._frame_count >= self._max_frames
        return path, reached_limit

    def stop(self, video_fps: float = 15.0) -> TimelapseResult | None:
        """Finalize session and optionally compile frames into an MP4 video."""
        if not self._active or self._output_dir is None:
            return None

        out_dir = self._output_dir
        count = self._frame_count
        paths = list(self._saved_paths)
        make_video = self._make_video

        self._active = False
        self._output_dir = None
        self._saved_paths = []

        video_path: Path | None = None
        if make_video and count >= 2:
            video_path = self._compile_video(paths, out_dir / "timelapse.mp4", fps=video_fps)

        return TimelapseResult(output_dir=out_dir, frame_count=count, video_path=video_path)

    @staticmethod
    def _compile_video(frame_paths: list[Path], final_mp4: Path, fps: float = 15.0) -> Path | None:
        first_data = np.frombuffer(frame_paths[0].read_bytes(), dtype=np.uint8)
        first_img = cv2.imdecode(first_data, cv2.IMREAD_COLOR)
        if first_img is None:
            return None

        h, w = first_img.shape[:2]
        fd, tmp_name = tempfile.mkstemp(prefix="scopelite_tl_", suffix=".mp4")
        os.close(fd)
        tmp_path = Path(tmp_name)

        writer = cv2.VideoWriter(str(tmp_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if not writer.isOpened():
            writer.release()
            tmp_path.unlink(missing_ok=True)
            return None

        try:
            for p in frame_paths:
                buf = np.frombuffer(p.read_bytes(), dtype=np.uint8)
                img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
                if img is None:
                    continue
                if img.shape[:2] != (h, w):
                    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_LINEAR)
                writer.write(img)
        finally:
            writer.release()

        shutil.move(str(tmp_path), str(final_mp4))
        return final_mp4
