"""Pure image orientation, tilt correction, digital zoom, and color adjustments."""

from __future__ import annotations

import cv2
import numpy as np


def _should_swap_axes(rotation: int) -> bool:
    """Return True when the output frame should swap width/height.

    Currently only exact 90° and 270° rotations swap axes so dragging the
    arbitrary-angle slider does not abruptly change frame dimensions.
    Kept as a helper so the policy can later become user-configurable.
    """
    return (rotation % 360) in (90, 270)


def apply_orientation(
    frame: np.ndarray,
    rotation: int = 0,
    flip_h: bool = False,
    flip_v: bool = False,
    tilt_correction: float = 0.0,
    *,
    fine_rotation: float | None = None,
) -> np.ndarray:
    """Apply rotation (0..359°), base tilt correction (-45..+45°), and flips.

    Tilt correction acts as a base offset so rotations are applied relative to
    the tilt-corrected orientation. To avoid double interpolation, arbitrary
    angles combine ``rotation + tilt_correction`` into a single affine warp.
    """
    if fine_rotation is not None and tilt_correction == 0.0:
        tilt_correction = fine_rotation

    result = frame
    rot = int(rotation) % 360
    tilt = float(tilt_correction)

    if _should_swap_axes(rot):
        if rot == 90:
            result = cv2.rotate(result, cv2.ROTATE_90_CLOCKWISE)
        elif rot == 270:
            result = cv2.rotate(result, cv2.ROTATE_90_COUNTERCLOCKWISE)
        rem_angle = tilt
    elif rot == 180:
        result = cv2.rotate(result, cv2.ROTATE_180)
        rem_angle = tilt
    else:
        rem_angle = rot + tilt

    # Normalize remaining affine rotation to (-180, 180]
    rem_angle = ((rem_angle + 180.0) % 360.0) - 180.0
    if rem_angle == -180.0:
        rem_angle = 180.0

    if abs(rem_angle) >= 0.01:
        h, w = result.shape[:2]
        center = (w / 2.0, h / 2.0)
        # Negative angle so positive values rotate clockwise (consistent with 90/180/270)
        matrix = cv2.getRotationMatrix2D(center, -rem_angle, 1.0)
        result = cv2.warpAffine(
            result,
            matrix,
            (w, h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(7, 10, 18),
        )

    if flip_h and flip_v:
        result = cv2.flip(result, -1)
    elif flip_h:
        result = cv2.flip(result, 1)
    elif flip_v:
        result = cv2.flip(result, 0)

    return result


def apply_image_adjustments(
    frame: np.ndarray,
    brightness: int = 0,
    contrast: int = 0,
    saturation: int = 0,
) -> np.ndarray:
    """Apply software brightness (-100..100), contrast (-100..100), and saturation (-100..100)."""
    if brightness == 0 and contrast == 0 and saturation == 0:
        return frame

    result = frame
    if brightness != 0 or contrast != 0:
        # alpha: 0.2 .. 2.0, beta: -100 .. +100
        alpha = 1.0 + (contrast / 100.0) if contrast >= 0 else max(0.2, 1.0 + (contrast / 125.0))
        beta = float(brightness) * 1.2
        result = cv2.convertScaleAbs(result, alpha=alpha, beta=beta)

    if saturation != 0:
        hsv = cv2.cvtColor(result, cv2.COLOR_BGR2HSV).astype(np.float32)
        sat_scale = max(0.0, 1.0 + (saturation / 100.0))
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * sat_scale, 0, 255)
        result = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    return result


def apply_digital_zoom(
    frame: np.ndarray,
    zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> np.ndarray:
    """Crop and resize a frame for digital zoom.

    Args:
        frame: Input BGR image.
        zoom: Zoom factor (>= 1.0). Values <= 1.0 return the frame unchanged.
        pan_x: Normalized horizontal pan offset in [-1.0, 1.0].
        pan_y: Normalized vertical pan offset in [-1.0, 1.0].
    """
    if zoom <= 1.0:
        return frame

    h, w = frame.shape[:2]
    crop_w = max(1, round(w / zoom))
    crop_h = max(1, round(h / zoom))

    max_dx = (w - crop_w) / 2.0
    max_dy = (h - crop_h) / 2.0

    clamped_px = max(-1.0, min(1.0, pan_x))
    clamped_py = max(-1.0, min(1.0, pan_y))

    cx = (w / 2.0) + clamped_px * max_dx
    cy = (h / 2.0) + clamped_py * max_dy

    x1 = round(cx - crop_w / 2.0)
    y1 = round(cy - crop_h / 2.0)
    x1 = max(0, min(w - crop_w, x1))
    y1 = max(0, min(h - crop_h, y1))

    cropped = frame[y1 : y1 + crop_h, x1 : x1 + crop_w]
    return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)
