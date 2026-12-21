"""Application bootstrap for ScopeLite."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from scopelite.config import AppConfig
from scopelite.ui.main_window import MainWindow
from scopelite.ui.theme import apply_theme


def resolve_asset_path(filename: str) -> Path:
    """Resolve an asset file path both in source checkout and PyInstaller bundles."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "scopelite" / "assets" / filename
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent / "assets" / filename


def run() -> int:
    """Start the ScopeLite GUI event loop."""
    app = QApplication(sys.argv)
    app.setApplicationName("ScopeLite")
    app.setOrganizationName("ScopeLite")

    icon_path = resolve_asset_path("scopelite.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    config = AppConfig.load()
    apply_theme(app, config.theme_mode)

    window = MainWindow(config=config)
    if icon_path.exists():
        window.setWindowIcon(QIcon(str(icon_path)))
    window.show()
    return app.exec()
