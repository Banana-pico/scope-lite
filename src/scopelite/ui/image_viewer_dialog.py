"""Lightweight modal image viewer dialog with prev/next navigation, zoom, and file actions."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QKeyEvent, QKeySequence, QPixmap, QShowEvent, QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
)

from scopelite.i18n import tr


class ImageViewerDialog(QDialog):
    """Modal image preview dialog supporting prev/next navigation, zoom, reveal, and delete."""

    file_deleted = Signal(Path)
    reveal_requested = Signal(Path)

    def __init__(
        self,
        image_paths: list[Path],
        current_path: Path,
        lang: str = "ja",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._lang = lang
        self._paths = list(image_paths)
        self._index = self._paths.index(current_path) if current_path in self._paths else 0
        self._zoom: float = 1.0
        self._fit_mode: bool = True
        self._pixmap: QPixmap = QPixmap()
        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.timeout.connect(self._reset_copy_button_text)

        self.resize(960, 680)
        self._build_ui()
        self._load_current()

    def _t(self, key: str, **kwargs: object) -> str:
        return tr(self._lang, key, **kwargs)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Scrollable image viewport
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setStyleSheet("QScrollArea { background-color: #070a12; border-radius: 6px; }")
        self._img_label = QLabel()
        self._img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_label.setStyleSheet("background: transparent;")
        self._scroll.setWidget(self._img_label)
        layout.addWidget(self._scroll, stretch=1)

        # Info + Controls row
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self._prev_btn = QPushButton(self._t("viewer_prev"))
        self._prev_btn.clicked.connect(self._prev_image)
        self._next_btn = QPushButton(self._t("viewer_next"))
        self._next_btn.clicked.connect(self._next_image)
        bar.addWidget(self._prev_btn)
        bar.addWidget(self._next_btn)

        self._info_label = QLabel()
        self._info_label.setObjectName("FieldLabel")
        bar.addWidget(self._info_label, stretch=1)

        zoom_out_btn = QPushButton("−")
        zoom_out_btn.setFixedWidth(32)
        zoom_out_btn.clicked.connect(lambda: self._adjust_zoom(0.8))
        zoom_fit_btn = QPushButton("Fit")
        zoom_fit_btn.setFixedWidth(44)
        zoom_fit_btn.clicked.connect(self._reset_fit)
        zoom_in_btn = QPushButton("＋")
        zoom_in_btn.setFixedWidth(32)
        zoom_in_btn.clicked.connect(lambda: self._adjust_zoom(1.25))
        bar.addWidget(zoom_out_btn)
        bar.addWidget(zoom_fit_btn)
        bar.addWidget(zoom_in_btn)

        self._copy_btn = QPushButton(self._t("viewer_copy"))
        self._copy_btn.clicked.connect(self._copy_current)
        reveal_btn = QPushButton(self._t("gallery_open_explorer"))
        reveal_btn.clicked.connect(self._reveal_current)
        delete_btn = QPushButton(self._t("gallery_delete"))
        delete_btn.clicked.connect(self._delete_current)
        close_btn = QPushButton(self._t("viewer_close"))
        close_btn.clicked.connect(self.accept)
        bar.addWidget(self._copy_btn)
        bar.addWidget(reveal_btn)
        bar.addWidget(delete_btn)
        bar.addWidget(close_btn)

        layout.addLayout(bar)

    def _current_path(self) -> Path | None:
        if 0 <= self._index < len(self._paths):
            return self._paths[self._index]
        return None

    def _load_current(self) -> None:
        path = self._current_path()
        if path is None:
            self.accept()
            return

        self.setWindowTitle(self._t("viewer_title", name=path.name))
        self._prev_btn.setEnabled(self._index > 0)
        self._next_btn.setEnabled(self._index < len(self._paths) - 1)

        img = QImage()
        try:
            img.loadFromData(path.read_bytes())
        except OSError:
            pass

        self._pixmap = QPixmap.fromImage(img) if not img.isNull() else QPixmap()
        self._copy_btn.setEnabled(not self._pixmap.isNull())
        self._reset_copy_button_text()
        size_kb = path.stat().st_size / 1024.0 if path.exists() else 0.0
        dims = f"{self._pixmap.width()}×{self._pixmap.height()}" if not self._pixmap.isNull() else "-"
        self._info_label.setText(
            f"[{self._index + 1}/{len(self._paths)}]  {path.name}  |  {dims}  |  {size_kb:.1f} KB"
        )
        self._fit_mode = True
        self._zoom = 1.0
        self._render_pixmap()

    def _render_pixmap(self) -> None:
        if self._pixmap.isNull():
            self._img_label.setPixmap(QPixmap())
            return

        if self._fit_mode:
            vp = self._scroll.viewport().size()
            scaled = self._pixmap.scaled(
                max(64, vp.width() - 12),
                max(64, vp.height() - 12),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._img_label.setPixmap(scaled)
        else:
            w = max(32, round(self._pixmap.width() * self._zoom))
            h = max(32, round(self._pixmap.height() * self._zoom))
            scaled = self._pixmap.scaled(
                w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self._img_label.setPixmap(scaled)

    def _adjust_zoom(self, factor: float) -> None:
        if self._fit_mode:
            self._fit_mode = False
            self._zoom = 1.0
        self._zoom = max(0.2, min(6.0, self._zoom * factor))
        self._render_pixmap()

    def _reset_fit(self) -> None:
        self._fit_mode = True
        self._zoom = 1.0
        self._render_pixmap()

    def _prev_image(self) -> None:
        if self._index > 0:
            self._index -= 1
            self._load_current()

    def _next_image(self) -> None:
        if self._index < len(self._paths) - 1:
            self._index += 1
            self._load_current()

    def _copy_current(self) -> None:
        if self._pixmap.isNull():
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setPixmap(self._pixmap)
            self._copy_btn.setText(self._t("viewer_copied"))
            self._copy_reset_timer.start(1500)

    def _reset_copy_button_text(self) -> None:
        self._copy_reset_timer.stop()
        self._copy_btn.setText(self._t("viewer_copy"))

    def _reveal_current(self) -> None:
        path = self._current_path()
        if path is not None:
            self.reveal_requested.emit(path)

    def _delete_current(self) -> None:
        path = self._current_path()
        if path is None:
            return
        reply = QMessageBox.question(
            self,
            self._t("gallery_delete_title"),
            self._t("gallery_delete_confirm", name=path.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            return
        self.file_deleted.emit(path)
        self._paths.pop(self._index)
        if not self._paths:
            self.accept()
            return
        self._index = min(self._index, len(self._paths) - 1)
        self._load_current()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._fit_mode:
            QTimer.singleShot(0, self._render_pixmap)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit_mode:
            self._render_pixmap()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta > 0:
            self._adjust_zoom(1.15)
        elif delta < 0:
            self._adjust_zoom(0.87)
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.matches(QKeySequence.StandardKey.Copy):
            self._copy_current()
            return
        if event.key() == Qt.Key.Key_Left:
            self._prev_image()
            return
        if event.key() == Qt.Key.Key_Right:
            self._next_image()
            return
        if event.key() == Qt.Key.Key_0:
            self._reset_fit()
            return
        super().keyPressEvent(event)
