"""Tests for shutter sound synthesis and gallery media scanning."""

import time
from pathlib import Path

import numpy as np

from scopelite.recording.snapshot import save_snapshot
from scopelite.recording.sound import build_shutter_wav_bytes
from scopelite.recording.video import VideoRecorder
from scopelite.ui.gallery_strip import scan_media_files


def test_shutter_wav_bytes_is_valid_riff_wav() -> None:
    data = build_shutter_wav_bytes()
    assert data[:4] == b"RIFF"
    assert data[8:12] == b"WAVE"
    assert len(data) > 1000


def test_scan_media_files_includes_images_and_mp4_newest_first(tmp_path: Path) -> None:
    save_dir = tmp_path / "ギャラリー検証"
    frame = np.full((120, 160, 3), 90, dtype=np.uint8)

    p_img = save_snapshot(frame, save_dir, image_format="png")
    time.sleep(0.05)

    rec = VideoRecorder()
    rec.start(save_dir=save_dir, width=160, height=120, fps=30.0, record_audio=False)
    for _ in range(5):
        rec.write_frame(frame)
    res = rec.stop()
    assert res is not None

    # Unrelated file should be ignored
    (save_dir / "notes.txt").write_text("ignore me", encoding="utf-8")

    items = scan_media_files(save_dir)
    assert len(items) == 2
    assert items[0].path == res.output_path
    assert items[0].is_video is True
    assert items[1].path == p_img
    assert items[1].is_video is False
