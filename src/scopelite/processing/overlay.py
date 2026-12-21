"""Measurement, calibration, scale bar, and annotation overlay data & rendering."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

# Nice round scale-bar lengths in millimeters
NICE_MM_STEPS: tuple[float, ...] = (
    0.01,
    0.02,
    0.05,
    0.1,
    0.2,
    0.5,
    1.0,
    2.0,
    5.0,
    10.0,
    20.0,
    50.0,
    100.0,
)


@dataclass(frozen=True)
class MeasurementLine:
    """A 2-point measurement line stored in normalized image coordinates [0..1]."""

    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class AnnotationItem:
    """An annotation item (arrow, rect, or text) in normalized image coordinates [0..1]."""

    kind: str  # "arrow", "rect", "text"
    x1: float
    y1: float
    x2: float = 0.0
    y2: float = 0.0
    color_bgr: tuple[int, int, int] = (59, 130, 246)  # BGR
    text: str = ""
    thickness: int = 2


def effective_px_per_mm(
    px_per_mm: float,
    base_width: int,
    current_width: int,
    zoom: float = 1.0,
) -> float:
    """Return effective pixels per millimeter adjusted for current resolution and zoom."""
    if px_per_mm <= 0.0 or base_width <= 0 or current_width <= 0:
        return 0.0
    return px_per_mm * (current_width / float(base_width)) * max(1.0, zoom)


def format_distance(pixel_dist: float, px_per_mm_eff: float) -> str:
    """Format a pixel distance as mm/um if calibrated, else px."""
    if px_per_mm_eff <= 0.0:
        return f"{pixel_dist:.1f} px"
    mm = pixel_dist / px_per_mm_eff
    if mm < 1.0:
        return f"{mm * 1000.0:.1f} um"
    return f"{mm:.2f} mm"


def compute_scale_bar(
    image_width: int,
    px_per_mm_eff: float,
    target_fraction: float = 0.18,
) -> tuple[int, str] | None:
    """Pick a clean round scale bar length in pixels and its label."""
    if px_per_mm_eff <= 0.0 or image_width <= 0:
        return None

    target_px = image_width * target_fraction
    target_mm = target_px / px_per_mm_eff

    best_mm = min(NICE_MM_STEPS, key=lambda step: abs(step - target_mm))
    bar_px = round(best_mm * px_per_mm_eff)
    if bar_px < 20 or bar_px > image_width * 0.45:
        return None

    if best_mm < 1.0:
        label = f"{best_mm * 1000.0:.0f} um"
    elif best_mm.is_integer():
        label = f"{int(best_mm)} mm"
    else:
        label = f"{best_mm:.1f} mm"
    return (bar_px, label)


def render_overlays_on_frame(
    frame: np.ndarray,
    measurements: list[MeasurementLine],
    annotations: list[AnnotationItem],
    px_per_mm: float = 0.0,
    base_width: int = 1280,
    show_scale_bar: bool = False,
    zoom: float = 1.0,
    scale_bar_style: str = "bar",
) -> np.ndarray:
    """Burn measurements, annotations, and scale bar onto a copy of a BGR frame."""
    if not measurements and not annotations and not show_scale_bar:
        return frame

    out = frame.copy()
    h, w = out.shape[:2]
    eff_ppm = effective_px_per_mm(px_per_mm, base_width, w, zoom=zoom)

    # 1. Scale grid / crosshair (underneath annotations so annotations remain legible)
    if show_scale_bar:
        bar_info = compute_scale_bar(w, eff_ppm)
        if bar_info is not None:
            bar_px, label = bar_info
            if scale_bar_style == "grid":
                grid_layer = out.copy()
                step = max(20, bar_px // 2 if bar_px >= 80 else bar_px)
                cx, cy = w // 2, h // 2
                for gx in range(cx % step, w, step):
                    cv2.line(grid_layer, (gx, 0), (gx, h), (220, 235, 255), 1)
                for gy in range(cy % step, h, step):
                    cv2.line(grid_layer, (0, gy), (w, gy), (220, 235, 255), 1)
                cv2.addWeighted(grid_layer, 0.32, out, 0.68, 0, out)
            elif scale_bar_style == "crosshair":
                cx, cy = w // 2, h // 2
                tick_step = max(12, bar_px // 4)
                cv2.line(out, (0, cy), (w, cy), (220, 240, 255), 1, cv2.LINE_AA)
                cv2.line(out, (cx, 0), (cx, h), (220, 240, 255), 1, cv2.LINE_AA)
                for k in range(-20, 21):
                    if k == 0:
                        continue
                    tick_len = 8 if k % 4 == 0 else 4
                    tx = cx + k * tick_step
                    if 0 <= tx < w:
                        cv2.line(out, (tx, cy - tick_len), (tx, cy + tick_len), (220, 240, 255), 1)
                    ty = cy + k * tick_step
                    if 0 <= ty < h:
                        cv2.line(out, (cx - tick_len, ty), (cx + tick_len, ty), (220, 240, 255), 1)

            # Bottom-right bar (simple bar or graduated ruler)
            margin = 24
            x2 = w - margin
            x1 = x2 - bar_px
            y = h - margin
            box_x1 = max(0, x1 - 12)
            box_y1 = max(0, y - 36)
            box_x2 = min(w, x2 + 12)
            box_y2 = min(h, y + 12)
            roi = out[box_y1:box_y2, box_x1:box_x2]
            dark = np.full_like(roi, (15, 23, 42))
            cv2.addWeighted(dark, 0.72, roi, 0.28, 0, roi)
            cv2.line(out, (x1, y), (x2, y), (255, 255, 255), 3)
            cv2.line(out, (x1, y - 7), (x1, y + 7), (255, 255, 255), 2)
            cv2.line(out, (x2, y - 7), (x2, y + 7), (255, 255, 255), 2)
            if scale_bar_style == "ruler":
                for sub in range(1, 5):
                    sx = round(x1 + bar_px * (sub / 5.0))
                    cv2.line(out, (sx, y - 5), (sx, y + 2), (255, 255, 255), 1)
            cv2.putText(
                out,
                label,
                (x1, y - 11),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

    # 2. Annotations
    for item in annotations:
        p1 = (round(item.x1 * w), round(item.y1 * h))
        p2 = (round(item.x2 * w), round(item.y2 * h))
        color = item.color_bgr
        thick = max(1, item.thickness)
        if item.kind == "arrow":
            cv2.arrowedLine(out, p1, p2, color, thick, tipLength=0.04)
        elif item.kind == "rect":
            cv2.rectangle(out, p1, p2, color, thick)
        elif item.kind == "text" and item.text:
            cv2.putText(
                out,
                item.text,
                p1,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 0),
                thick + 2,
                cv2.LINE_AA,
            )
            cv2.putText(
                out,
                item.text,
                p1,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                thick,
                cv2.LINE_AA,
            )

    # 3. Measurements
    for line in measurements:
        p1 = (round(line.x1 * w), round(line.y1 * h))
        p2 = (round(line.x2 * w), round(line.y2 * h))
        px_dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        label = format_distance(px_dist, eff_ppm)
        cv2.line(out, p1, p2, (0, 230, 255), 2, cv2.LINE_AA)
        cv2.circle(out, p1, 4, (0, 230, 255), -1)
        cv2.circle(out, p2, 4, (0, 230, 255), -1)
        mid = ((p1[0] + p2[0]) // 2 + 6, (p1[1] + p2[1]) // 2 - 6)
        cv2.putText(out, label, mid, cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(
            out, label, mid, cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 230, 255), 2, cv2.LINE_AA
        )

    return out
