"""Tests for orientation and digital zoom transforms."""

import numpy as np

from scopelite.processing.transform import apply_digital_zoom, apply_orientation


def test_rotation_and_flips() -> None:
    img = np.zeros((40, 60, 3), dtype=np.uint8)
    img[0, 0] = [10, 20, 30]  # top-left marker

    rot90 = apply_orientation(img, rotation=90)
    assert rot90.shape == (60, 40, 3)
    assert tuple(rot90[0, -1]) == (10, 20, 30)

    rot180 = apply_orientation(img, rotation=180)
    assert rot180.shape == (40, 60, 3)
    assert tuple(rot180[-1, -1]) == (10, 20, 30)

    flipped_h = apply_orientation(img, flip_h=True)
    assert tuple(flipped_h[0, -1]) == (10, 20, 30)

    flipped_v = apply_orientation(img, flip_v=True)
    assert tuple(flipped_v[-1, 0]) == (10, 20, 30)


def test_arbitrary_rotation_and_tilt_correction() -> None:
    img = np.full((40, 60, 3), 120, dtype=np.uint8)

    # Arbitrary rotation preserves frame dimensions
    arb = apply_orientation(img, rotation=35, tilt_correction=2.5)
    assert arb.shape == (40, 60, 3)

    # Exact 90/270 swaps axes even when tilt_correction is set
    rot90_tilt = apply_orientation(img, rotation=90, tilt_correction=2.5)
    assert rot90_tilt.shape == (60, 40, 3)

    rot270_tilt = apply_orientation(img, rotation=270, tilt_correction=-1.5)
    assert rot270_tilt.shape == (60, 40, 3)

    # 360° behaves identically to 0°
    rot360 = apply_orientation(img, rotation=360, tilt_correction=0.0)
    assert np.array_equal(rot360, img)

    # Non-zero small tilt (0.1°) is applied
    small_tilt = apply_orientation(img, rotation=0, tilt_correction=0.1)
    assert small_tilt.shape == (40, 60, 3)


def test_digital_zoom_preserves_dimensions_and_crops_center() -> None:
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    img[40:60, 80:120] = [0, 255, 0]  # green center patch

    unchanged = apply_digital_zoom(img, zoom=1.0)
    assert unchanged is img

    zoomed = apply_digital_zoom(img, zoom=2.0, pan_x=0.0, pan_y=0.0)
    assert zoomed.shape == (100, 200, 3)
    # Center pixel must still be green
    assert tuple(zoomed[50, 100]) == (0, 255, 0)
