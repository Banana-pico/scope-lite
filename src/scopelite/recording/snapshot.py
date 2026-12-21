"""Still image snapshot saving with Unicode-safe Windows paths."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import cv2
import numpy as np


def generate_timestamp_path(save_dir: Path, ext: str, now: datetime | None = None) -> Path:
    """Build a collision-free YYYYMMDD_HHMMSS.<ext> file path inside save_dir."""
    ext_clean = ext.lstrip(".").lower()
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    candidate = save_dir / f"{stamp}.{ext_clean}"
    counter = 1
    while candidate.exists():
        candidate = save_dir / f"{stamp}_{counter:02d}.{ext_clean}"
        counter += 1
    return candidate


def save_snapshot(
    frame: np.ndarray,
    save_dir: Path,
    image_format: str = "png",
    jpg_quality: int = 95,
    now: datetime | None = None,
) -> Path:
    """Save a BGR frame as PNG or JPG using imencode (supports non-ASCII paths)."""
    save_dir.mkdir(parents=True, exist_ok=True)
    fmt = image_format.lower()
    if fmt not in ("png", "jpg"):
        fmt = "png"

    output_path = generate_timestamp_path(save_dir, fmt, now=now)
    encode_ext = ".png" if fmt == "png" else ".jpg"
    params = [cv2.IMWRITE_JPEG_QUALITY, max(10, min(100, jpg_quality))] if fmt == "jpg" else []

    ok, encoded = cv2.imencode(encode_ext, frame, params)
    if not ok:
        raise RuntimeError(f"画像のエンコードに失敗しました: {output_path}")

    output_path.write_bytes(encoded.tobytes())
    return output_path
