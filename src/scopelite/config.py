"""Application configuration management (JSON in %APPDATA%\\ScopeLite)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def default_save_dir() -> Path:
    """Return the default capture directory (Pictures\\ScopeLite)."""
    pictures = Path.home() / "Pictures"
    if not pictures.exists():
        pictures = Path.home()
    return pictures / "ScopeLite"


def default_config_path() -> Path:
    """Return the platform-appropriate config.json path."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "ScopeLite" / "config.json"
    return Path.home() / ".scopelite" / "config.json"


@dataclass
class AppConfig:
    """Persistent user settings for ScopeLite."""

    language: str = "ja"  # "ja" or "en"
    theme_mode: str = "dark"  # "system", "dark", "light"
    camera_name: str = ""
    resolution: list[int] = field(default_factory=lambda: [1280, 720])
    save_dir: str = field(default_factory=lambda: str(default_save_dir()))
    image_format: str = "png"  # "png" or "jpg"
    jpg_quality: int = 95
    rotation: int = 0  # 0 to 359 degrees
    tilt_correction: float = 0.0  # -45.0 to +45.0 degrees (0.1° step)
    flip_h: bool = False
    flip_v: bool = False
    apply_zoom_to_capture: bool = False
    record_audio: bool = False
    audio_device_name: str = ""
    shutter_sound: bool = False
    gallery_expanded: bool = True
    # Image adjustments, measurement, overlay, and timelapse settings
    brightness: int = 0  # -100 to +100
    contrast: int = 0  # -100 to +100
    saturation: int = 0  # -100 to +100
    px_per_mm: float = 0.0  # 0.0 means uncalibrated
    calibration_base_width: int = 1280
    calibration_presets: dict[str, dict[str, float | int]] = field(default_factory=dict)
    active_calibration_preset: str = ""
    show_scale_bar: bool = False
    scale_bar_style: str = "bar"  # "bar", "ruler", "crosshair", "grid"
    burn_overlays_to_capture: bool = True
    timelapse_interval_sec: float = 5.0
    timelapse_max_frames: int = 0  # 0 = unlimited
    timelapse_make_video: bool = True
    window_geometry: list[int] | None = None

    def normalized(self) -> AppConfig:
        """Clamp and sanitize field values."""
        if self.language not in ("ja", "en"):
            self.language = "ja"
        if self.theme_mode not in ("system", "dark", "light"):
            self.theme_mode = "dark"
        if self.image_format not in ("png", "jpg"):
            self.image_format = "png"
        self.jpg_quality = max(10, min(100, int(self.jpg_quality)))
        self.rotation = int(self.rotation) % 360
        self.tilt_correction = round(max(-45.0, min(45.0, float(self.tilt_correction))), 1)
        if self.tilt_correction == 0.0:
            self.tilt_correction = 0.0  # avoid -0.0
        self.brightness = max(-100, min(100, int(self.brightness)))
        self.contrast = max(-100, min(100, int(self.contrast)))
        self.saturation = max(-100, min(100, int(self.saturation)))
        self.px_per_mm = max(0.0, float(self.px_per_mm))
        self.calibration_base_width = max(160, int(self.calibration_base_width))
        cleaned_presets: dict[str, dict[str, float | int]] = {}
        if isinstance(self.calibration_presets, dict):
            for name, entry in self.calibration_presets.items():
                key = str(name).strip()
                if not key or not isinstance(entry, dict):
                    continue
                ppm = float(entry.get("px_per_mm", 0.0))
                bw = int(entry.get("base_width", 1280))
                if ppm > 0.0:
                    cleaned_presets[key] = {"px_per_mm": ppm, "base_width": max(160, bw)}
        self.calibration_presets = cleaned_presets
        if self.active_calibration_preset not in self.calibration_presets:
            self.active_calibration_preset = ""
        if self.scale_bar_style not in ("bar", "ruler", "crosshair", "grid"):
            self.scale_bar_style = "bar"
        self.timelapse_interval_sec = max(0.5, min(86400.0, float(self.timelapse_interval_sec)))
        self.timelapse_max_frames = max(0, int(self.timelapse_max_frames))
        if not isinstance(self.resolution, list) or len(self.resolution) != 2:
            self.resolution = [1280, 720]
        else:
            self.resolution = [max(160, int(self.resolution[0])), max(120, int(self.resolution[1]))]
        if not self.save_dir:
            self.save_dir = str(default_save_dir())
        return self

    @classmethod
    def load(cls, path: Path | None = None) -> AppConfig:
        """Load configuration from JSON, falling back to defaults on error."""
        cfg_path = path or default_config_path()
        if not cfg_path.exists():
            return cls().normalized()
        try:
            raw: dict[str, Any] = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls().normalized()

        valid_keys = set(cls.__dataclass_fields__.keys())
        filtered = {k: v for k, v in raw.items() if k in valid_keys}
        # Migrate legacy fine_rotation into tilt_correction / rotation
        if "tilt_correction" not in raw and "fine_rotation" in raw:
            try:
                legacy_fine = float(raw["fine_rotation"])
            except (TypeError, ValueError):
                legacy_fine = 0.0
            if abs(legacy_fine) <= 45.0:
                filtered["tilt_correction"] = legacy_fine
            else:
                base_rot = int(filtered.get("rotation", 0))
                whole = round(legacy_fine)
                filtered["rotation"] = (base_rot + whole) % 360
                filtered["tilt_correction"] = round(legacy_fine - whole, 1)
        return cls(**filtered).normalized()

    def save(self, path: Path | None = None) -> Path:
        """Persist configuration to JSON."""
        cfg_path = path or default_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        self.normalized()
        cfg_path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return cfg_path
