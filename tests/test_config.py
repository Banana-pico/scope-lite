"""Tests for AppConfig persistence and normalization."""

from pathlib import Path

from scopelite.config import AppConfig


def test_config_roundtrip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    cfg = AppConfig(
        language="en",
        camera_name="Digital Microscope",
        resolution=[1280, 720],
        save_dir=str(tmp_path / "保存先"),
        image_format="jpg",
        jpg_quality=90,
        rotation=90,
        flip_h=True,
        flip_v=False,
        apply_zoom_to_capture=True,
        record_audio=True,
        audio_device_name="マイク (Digital Microscope)",
    )
    cfg.save(cfg_path)

    loaded = AppConfig.load(cfg_path)
    assert loaded.language == "en"
    assert loaded.camera_name == "Digital Microscope"
    assert loaded.resolution == [1280, 720]
    assert loaded.image_format == "jpg"
    assert loaded.jpg_quality == 90
    assert loaded.rotation == 90
    assert loaded.flip_h is True
    assert loaded.record_audio is True
    assert loaded.audio_device_name == "マイク (Digital Microscope)"


def test_config_normalization_clamps_invalid_values(tmp_path: Path) -> None:
    cfg_path = tmp_path / "bad.json"
    cfg_path.write_text(
        (
            '{"language": "fr", "image_format": "bmp", "rotation": 405, '
            '"tilt_correction": 90.26, "jpg_quality": 999}'
        ),
        encoding="utf-8",
    )
    loaded = AppConfig.load(cfg_path)
    assert loaded.language == "ja"
    assert loaded.image_format == "png"
    assert loaded.rotation == 45
    assert loaded.tilt_correction == 45.0
    assert loaded.jpg_quality == 100


def test_config_migrates_legacy_fine_rotation(tmp_path: Path) -> None:
    # Small legacy fine_rotation moves to tilt_correction
    small_path = tmp_path / "legacy_small.json"
    small_path.write_text('{"rotation": 90, "fine_rotation": -12.34}', encoding="utf-8")
    loaded_small = AppConfig.load(small_path)
    assert loaded_small.rotation == 90
    assert loaded_small.tilt_correction == -12.3

    # Large legacy fine_rotation folds into rotation + fractional tilt_correction
    large_path = tmp_path / "legacy_large.json"
    large_path.write_text('{"rotation": 90, "fine_rotation": 100.0}', encoding="utf-8")
    loaded_large = AppConfig.load(large_path)
    assert loaded_large.rotation == 190
    assert loaded_large.tilt_correction == 0.0


def test_calibration_presets_roundtrip(tmp_path: Path) -> None:
    cfg_path = tmp_path / "presets.json"
    cfg = AppConfig(
        px_per_mm=240.5,
        calibration_base_width=1280,
        calibration_presets={
            "最小倍率": {"px_per_mm": 62.5, "base_width": 1280},
            "最大倍率": {"px_per_mm": 240.5, "base_width": 1280},
        },
        active_calibration_preset="最大倍率",
    )
    cfg.save(cfg_path)

    loaded = AppConfig.load(cfg_path)
    assert loaded.active_calibration_preset == "最大倍率"
    assert loaded.calibration_presets["最小倍率"]["px_per_mm"] == 62.5
    assert loaded.calibration_presets["最大倍率"]["px_per_mm"] == 240.5


def test_version_consistency_across_project_files() -> None:
    import re
    import tomllib

    from scopelite import __version__

    root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == __version__

    iss_text = (root / "installer" / "ScopeLite.iss").read_text(encoding="utf-8")
    match = re.search(r'#define\s+MyAppVersion\s+"([^"]+)"', iss_text)
    assert match is not None
    assert match.group(1) == __version__
