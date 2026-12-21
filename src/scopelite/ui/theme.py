"""Dark and Light theme stylesheets with Windows / Qt system theme detection."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #0b0f19;
    color: #e5e7eb;
    font-family: "Yu Gothic UI", "Meiryo UI", "Segoe UI", sans-serif;
    font-size: 12px;
}

QWidget {
    color: #e5e7eb;
}

QFrame#HeaderBar {
    background-color: #0f1524;
    border-bottom: 1px solid #1e293b;
}

QLabel#AppTitle {
    color: #f8fafc;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.5px;
}

QLabel#AppSubtitle {
    color: #94a3b8;
    font-size: 10px;
    letter-spacing: 1.2px;
}

QLabel#VersionBadge {
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
}

QFrame#PreviewFrame {
    background-color: #070a12;
    border: 1px solid #1e293b;
    border-radius: 8px;
}

QTabWidget::pane {
    border: none;
    background: transparent;
}

QScrollArea#SidebarScroll, QWidget#ScrollInner {
    background: transparent;
}

QTabBar::tab {
    background-color: #111827;
    color: #94a3b8;
    border: 1px solid #1f293d;
    border-radius: 6px;
    padding: 6px 14px;
    margin-right: 6px;
    margin-bottom: 6px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #2563eb;
    border-color: #3b82f6;
    color: #ffffff;
}

QTabBar::tab:hover:!selected {
    border-color: #3b82f6;
    color: #e2e8f0;
}

QFrame#SideCard {
    background-color: #111827;
    border: 1px solid #1f293d;
    border-radius: 8px;
}

QLabel#CardTitle {
    color: #cbd5e1;
    font-size: 12px;
    font-weight: 700;
}

QLabel#FieldLabel {
    color: #94a3b8;
    font-size: 11px;
}

QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #0b1120;
    color: #f1f5f9;
    border: 1px solid #26334d;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 20px;
}

QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #3b82f6;
}

QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    width: 22px;
    background-color: #161f33;
    border-left: 1px solid #26334d;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-position: top right;
    border-top-right-radius: 5px;
    border-bottom: 1px solid #26334d;
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 5px;
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #1e2b45;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid #e2e8f0;
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #e2e8f0;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #111827;
    color: #f1f5f9;
    selection-background-color: #2563eb;
    border: 1px solid #26334d;
}

QPushButton {
    background-color: #161f33;
    color: #e2e8f0;
    border: 1px solid #26334d;
    border-radius: 6px;
    padding: 6px 10px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1e2b45;
    border-color: #3b82f6;
}

QPushButton:pressed {
    background-color: #0f172a;
}

QPushButton:disabled {
    color: #64748b;
    background-color: #111827;
    border-color: #1e293b;
}

QPushButton[segmented="true"] {
    background-color: #0f172a;
    border: 1px solid #26334d;
    border-radius: 5px;
    padding: 5px 6px;
    font-weight: 600;
    color: #94a3b8;
}

QPushButton[segmented="true"]:hover {
    border-color: #3b82f6;
    color: #e2e8f0;
}

QPushButton[segmented="true"]:checked {
    background-color: #2563eb;
    border-color: #3b82f6;
    color: #ffffff;
}

QPushButton#RecordButton[recording="true"] {
    background-color: #dc2626;
    border-color: #ef4444;
    color: #ffffff;
    font-weight: 700;
}

QPushButton#RecordButton[recording="true"]:hover {
    background-color: #b91c1c;
}

QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #334155;
    background-color: #0b1120;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #3b82f6;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #26334d;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #3b82f6;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #f8fafc;
    border: 2px solid #2563eb;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 6px;
}

QFrame#FooterBar {
    background-color: #0f1524;
    border-top: 1px solid #1e293b;
}

QLabel#StatusPill {
    border-radius: 4px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 11px;
    color: #ffffff;
}

QLabel#StatusPill[state="live"] {
    background-color: #15803d;
}

QLabel#StatusPill[state="rec"] {
    background-color: #dc2626;
}

QLabel#StatusPill[state="wait"] {
    background-color: #b45309;
}

QLabel#FooterStatus {
    color: #cbd5e1;
    font-size: 12px;
}

QLabel#ShortcutsHint {
    color: #64748b;
    font-size: 11px;
}

QListWidget#GalleryList {
    background-color: #0b1120;
    border: 1px solid #1e293b;
    border-radius: 6px;
    padding: 2px;
    color: #cbd5e1;
    font-size: 10px;
}

QListWidget#GalleryList::item {
    border-radius: 5px;
    padding: 3px;
}

QListWidget#GalleryList::item:hover {
    background-color: #1e293b;
}

QListWidget#GalleryList::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
"""

LIGHT_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #f1f5f9;
    color: #0f172a;
    font-family: "Yu Gothic UI", "Meiryo UI", "Segoe UI", sans-serif;
    font-size: 12px;
}

QWidget {
    color: #0f172a;
}

QFrame#HeaderBar {
    background-color: #ffffff;
    border-bottom: 1px solid #cbd5e1;
}

QLabel#AppTitle {
    color: #0f172a;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.5px;
}

QLabel#AppSubtitle {
    color: #64748b;
    font-size: 10px;
    letter-spacing: 1.2px;
}

QLabel#VersionBadge {
    color: #64748b;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
}

QFrame#PreviewFrame {
    background-color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
}

QTabWidget::pane {
    border: none;
    background: transparent;
}

QScrollArea#SidebarScroll, QWidget#ScrollInner {
    background: transparent;
}

QTabBar::tab {
    background-color: #e2e8f0;
    color: #475569;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 14px;
    margin-right: 6px;
    margin-bottom: 6px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}

QTabBar::tab:hover:!selected {
    border-color: #2563eb;
    color: #0f172a;
}

QFrame#SideCard {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
}

QLabel#CardTitle {
    color: #1e293b;
    font-size: 12px;
    font-weight: 700;
}

QLabel#FieldLabel {
    color: #475569;
    font-size: 11px;
}

QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 20px;
}

QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #2563eb;
}

QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    width: 22px;
    background-color: #e2e8f0;
    border-left: 1px solid #cbd5e1;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-position: top right;
    border-top-right-radius: 5px;
    border-bottom: 1px solid #cbd5e1;
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 5px;
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #cbd5e1;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid #0f172a;
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #0f172a;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    border: 1px solid #cbd5e1;
}

QPushButton {
    background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 10px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #eff6ff;
    border-color: #2563eb;
}

QPushButton:pressed {
    background-color: #dbeafe;
}

QPushButton:disabled {
    color: #94a3b8;
    background-color: #f1f5f9;
    border-color: #e2e8f0;
}

QPushButton[segmented="true"] {
    background-color: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    padding: 5px 6px;
    font-weight: 600;
    color: #475569;
}

QPushButton[segmented="true"]:hover {
    border-color: #2563eb;
    color: #0f172a;
}

QPushButton[segmented="true"]:checked {
    background-color: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}

QPushButton#RecordButton[recording="true"] {
    background-color: #dc2626;
    border-color: #ef4444;
    color: #ffffff;
    font-weight: 700;
}

QPushButton#RecordButton[recording="true"]:hover {
    background-color: #b91c1c;
}

QCheckBox {
    spacing: 8px;
    color: #0f172a;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #94a3b8;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #2563eb;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #cbd5e1;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #2563eb;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #ffffff;
    border: 2px solid #2563eb;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 6px;
}

QFrame#FooterBar {
    background-color: #ffffff;
    border-top: 1px solid #cbd5e1;
}

QLabel#StatusPill {
    border-radius: 4px;
    padding: 2px 10px;
    font-weight: 700;
    font-size: 11px;
    color: #ffffff;
}

QLabel#StatusPill[state="live"] {
    background-color: #16a34a;
}

QLabel#StatusPill[state="rec"] {
    background-color: #dc2626;
}

QLabel#StatusPill[state="wait"] {
    background-color: #d97706;
}

QLabel#FooterStatus {
    color: #334155;
    font-size: 12px;
}

QLabel#ShortcutsHint {
    color: #64748b;
    font-size: 11px;
}

QListWidget#GalleryList {
    background-color: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 2px;
    color: #334155;
    font-size: 10px;
}

QListWidget#GalleryList::item {
    border-radius: 5px;
    padding: 3px;
}

QListWidget#GalleryList::item:hover {
    background-color: #e2e8f0;
}

QListWidget#GalleryList::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
"""


def detect_system_theme(app: QApplication | None = None) -> str:
    """Detect OS color scheme ('dark' or 'light')."""
    qapp = app or QApplication.instance()
    if isinstance(qapp, QApplication):
        scheme = qapp.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Light:
            return "light"
        if scheme == Qt.ColorScheme.Dark:
            return "dark"

    # Fallback: Windows registry AppsUseLightTheme
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if int(value) == 1 else "dark"
    except (ImportError, OSError, ValueError):
        return "dark"


def resolve_theme(mode: str, app: QApplication | None = None) -> str:
    """Resolve 'system' / 'dark' / 'light' to concrete 'dark' or 'light'."""
    if mode == "light":
        return "light"
    if mode == "dark":
        return "dark"
    return detect_system_theme(app)


def _build_palette(theme: str) -> QPalette:
    """Build an explicit QPalette so popups and native widgets match the chosen theme."""
    pal = QPalette()
    if theme == "light":
        pal.setColor(QPalette.ColorRole.Window, QColor("#f1f5f9"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#0f172a"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f8fafc"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#0f172a"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#f8fafc"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#0f172a"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#2563eb"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#0f172a"))
    else:
        pal.setColor(QPalette.ColorRole.Window, QColor("#0b0f19"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#e5e7eb"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#111827"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#0f172a"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#f1f5f9"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#161f33"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#e2e8f0"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#2563eb"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#111827"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#f1f5f9"))
    return pal


def apply_theme(app: QApplication | None, mode: str) -> str:
    """Apply Fusion style, explicit palette, and stylesheet to QApplication."""
    qapp = app or QApplication.instance()
    resolved = resolve_theme(mode, qapp if isinstance(qapp, QApplication) else None)
    if isinstance(qapp, QApplication):
        # Fusion avoids Windows 11 dark-mode override on QComboBox popups & checked buttons
        qapp.setStyle("Fusion")
        qapp.setPalette(_build_palette(resolved))
        qapp.setStyleSheet(LIGHT_STYLESHEET if resolved == "light" else DARK_STYLESHEET)
    return resolved
