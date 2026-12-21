"""Tests for snapshot saving and MP4 video recording (including Unicode paths)."""

from datetime import datetime
from pathlib import Path

import numpy as np

from scopelite.recording.snapshot import save_snapshot
from scopelite.recording.video import VideoRecorder


def test_snapshot_png_and_jpg_with_japanese_path(tmp_path: Path) -> None:
    save_dir = tmp_path / "顕微鏡キャプチャ"
    frame = np.full((120, 160, 3), 128, dtype=np.uint8)
    fixed_time = datetime(2026, 12, 15, 6, 30, 0)

    p1 = save_snapshot(frame, save_dir, image_format="png", now=fixed_time)
    p2 = save_snapshot(frame, save_dir, image_format="png", now=fixed_time)
    p3 = save_snapshot(frame, save_dir, image_format="jpg", jpg_quality=90, now=fixed_time)

    assert p1.name == "20261215_063000.png"
    assert p2.name == "20261215_063000_01.png"
    assert p3.name == "20261215_063000.jpg"
    assert p1.stat().st_size > 0
    assert p2.stat().st_size > 0
    assert p3.stat().st_size > 0


def test_video_recorder_silent_mp4_japanese_path(tmp_path: Path) -> None:
    save_dir = tmp_path / "録画テスト"
    rec = VideoRecorder()
    out_path = rec.start(save_dir=save_dir, width=320, height=240, fps=30.0, record_audio=False)
    assert rec.is_recording is True

    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    for _ in range(10):
        rec.write_frame(frame)

    result = rec.stop()
    assert result is not None
    assert rec.is_recording is False
    assert result.output_path == out_path
    assert result.frame_count == 10
    assert result.output_path.exists()
    assert result.output_path.stat().st_size > 0
