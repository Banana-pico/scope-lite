"""Tests for tilt correction, image adjustments, overlays, and timelapse."""

from datetime import datetime
from pathlib import Path

import numpy as np

from scopelite.processing.overlay import (
    AnnotationItem,
    MeasurementLine,
    compute_scale_bar,
    effective_px_per_mm,
    format_distance,
    render_overlays_on_frame,
)
from scopelite.processing.transform import apply_image_adjustments, apply_orientation
from scopelite.recording.timelapse import TimelapseSession
from scopelite.ui.theme import resolve_theme


def test_theme_mode_resolution() -> None:
    assert resolve_theme("dark") == "dark"
    assert resolve_theme("light") == "light"
    assert resolve_theme("system") in ("dark", "light")


def test_tilt_correction_and_image_adjustments() -> None:
    frame = np.full((120, 160, 3), 100, dtype=np.uint8)

    rotated = apply_orientation(frame, rotation=30, tilt_correction=2.5)
    assert rotated.shape == frame.shape

    brighter = apply_image_adjustments(frame, brightness=40, contrast=20, saturation=10)
    assert brighter.shape == frame.shape
    assert int(brighter.mean()) > int(frame.mean())

    unchanged = apply_image_adjustments(frame, brightness=0, contrast=0, saturation=0)
    assert unchanged is frame


def test_calibration_scale_bar_and_overlay_burn() -> None:
    eff = effective_px_per_mm(px_per_mm=100.0, base_width=1280, current_width=1280, zoom=2.0)
    assert eff == 200.0
    assert format_distance(200.0, eff) == "1.00 mm"
    assert format_distance(50.0, eff) == "250.0 um"
    assert format_distance(50.0, 0.0) == "50.0 px"

    bar = compute_scale_bar(image_width=1280, px_per_mm_eff=eff)
    assert bar is not None
    bar_px, label = bar
    assert bar_px == 200
    assert label == "1 mm"

    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    for style in ("bar", "ruler", "crosshair", "grid"):
        burned = render_overlays_on_frame(
            frame,
            measurements=[MeasurementLine(0.2, 0.2, 0.5, 0.2)],
            annotations=[
                AnnotationItem(kind="arrow", x1=0.1, y1=0.1, x2=0.3, y2=0.3),
                AnnotationItem(kind="rect", x1=0.6, y1=0.4, x2=0.8, y2=0.7),
                AnnotationItem(kind="text", x1=0.1, y1=0.8, text="R102"),
            ],
            px_per_mm=100.0,
            base_width=640,
            show_scale_bar=True,
            zoom=1.0,
            scale_bar_style=style,
        )
        assert burned.shape == frame.shape
        assert int(burned.sum()) > 0


def test_timelapse_session_saves_frames_and_compiles_mp4(tmp_path: Path) -> None:
    save_dir = tmp_path / "タイムラプス検証"
    session = TimelapseSession()
    out_dir = session.start(
        save_dir=save_dir,
        image_format="png",
        max_frames=3,
        make_video=True,
        now=datetime(2026, 12, 15, 7, 0, 0),
    )
    assert out_dir.name == "TL_20261215_070000"

    frame = np.full((240, 320, 3), 80, dtype=np.uint8)
    for i in range(3):
        saved, limit = session.capture_frame(frame)
        assert saved is not None and saved.exists()
        assert limit is (i == 2)

    res = session.stop(video_fps=10.0)
    assert res is not None
    assert res.frame_count == 3
    assert res.video_path is not None
    assert res.video_path.exists()
    assert res.video_path.stat().st_size > 0
