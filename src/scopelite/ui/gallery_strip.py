"""Collapsible bottom filmstrip gallery for captured images and MP4 videos."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
from PySide6.QtCore import QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QVBoxLayout,
)

from scopelite.i18n import tr

IMAGE_EXTS = {".png", ".jpg", ".jpeg"}
VIDEO_EXTS = {".mp4"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS


@dataclass(frozen=True)
class GalleryItem:
    """Metadata for one captured image or video file."""

    path: Path
    is_video: bool
    mtime: float
    size_bytes: int


def scan_media_files(save_dir: Path, limit: int = 80) -> list[GalleryItem]:
    """Scan save_dir for PNG/JPG images and MP4 videos, newest first."""
    if not save_dir.exists() or not save_dir.is_dir():
        return []

    items: list[GalleryItem] = []
    try:
        for entry in save_dir.iterdir():
            if not entry.is_file():
                continue
            ext = entry.suffix.lower()
            if ext not in MEDIA_EXTS:
                continue
            try:
                st = entry.stat()
            except OSError:
                continue
            items.append(
                GalleryItem(
                    path=entry,
                    is_video=(ext in VIDEO_EXTS),
                    mtime=st.st_mtime,
                    size_bytes=st.st_size,
                )
            )
    except OSError:
        return []

    items.sort(key=lambda it: it.mtime, reverse=True)
    return items[:limit]


def load_thumbnail(path: Path, thumb_size: tuple[int, int] = (120, 68)) -> QPixmap:
    """Create a letterboxed thumbnail QPixmap for an image or MP4 video."""
    tw, th = thumb_size
    canvas = QPixmap(tw, th)
    canvas.fill(QColor("#0f172a"))

    is_video = path.suffix.lower() in VIDEO_EXTS
    src_img: QImage | None = None

    if is_video:
        cap = cv2.VideoCapture(str(path))
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                fh, fw, ch = rgb.shape
                src_img = QImage(rgb.data, fw, fh, ch * fw, QImage.Format.Format_RGB888).copy()
        cap.release()
    else:
        try:
            data = path.read_bytes()
            img = QImage()
            if img.loadFromData(data):
                src_img = img
        except OSError:
            src_img = None

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if src_img is not None and not src_img.isNull():
        scaled = src_img.scaled(
            tw, th, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        x = (tw - scaled.width()) // 2
        y = (th - scaled.height()) // 2
        painter.drawImage(x, y, scaled)
    else:
        painter.setPen(QColor("#64748b"))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRectF(0, 0, tw, th), Qt.AlignmentFlag.AlignCenter, "MP4" if is_video else "IMG")

    if is_video:
        badge = QRectF(tw - 46, th - 20, 42, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(15, 23, 42, 220))
        painter.drawRoundedRect(badge, 4, 4)
        painter.setPen(QColor("#38bdf8"))
        bfont = QFont()
        bfont.setPointSize(8)
        bfont.setBold(True)
        painter.setFont(bfont)
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, "▶ MP4")

    painter.end()
    return canvas


class _HorizontalFilmstripList(QListWidget):
    """Single-row horizontal icon list where mouse wheel scrolls horizontally."""

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y() or event.angleDelta().x()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - delta)
        event.accept()


class GalleryStripWidget(QFrame):
    """Collapsible horizontal thumbnail strip showing captures in the save folder."""

    item_opened = Signal(Path)
    copy_requested = Signal(Path)
    reveal_requested = Signal(Path)
    delete_requested = Signal(Path)
    expanded_changed = Signal(bool)

    THUMB_W = 120
    THUMB_H = 68

    def __init__(self, lang: str = "ja", expanded: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SideCard")
        self._lang = lang
        self._expanded = expanded
        self._save_dir: Path | None = None
        self._items: list[GalleryItem] = []
        self._thumb_cache: dict[tuple[Path, float], QIcon] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 6)
        layout.setSpacing(5)

        # Header row
        header = QHBoxLayout()
        header.setSpacing(6)
        self._toggle_btn = QPushButton()
        self._toggle_btn.setFlat(True)
        self._toggle_btn.setStyleSheet("text-align: left; font-weight: 700; padding: 2px 6px;")
        self._toggle_btn.clicked.connect(self.toggle_expanded)
        header.addWidget(self._toggle_btn)

        self._empty_label = QLabel()
        self._empty_label.setObjectName("FieldLabel")
        header.addWidget(self._empty_label)
        header.addStretch(1)

        self._refresh_btn = QPushButton("↻")
        self._refresh_btn.setFixedSize(28, 24)
        self._refresh_btn.clicked.connect(self.refresh)
        header.addWidget(self._refresh_btn)
        layout.addLayout(header)

        # Horizontal filmstrip list
        self._list = _HorizontalFilmstripList(self)
        self._list.setObjectName("GalleryList")
        self._list.setViewMode(QListView.ViewMode.IconMode)
        self._list.setFlow(QListView.Flow.LeftToRight)
        self._list.setWrapping(False)
        self._list.setResizeMode(QListView.ResizeMode.Adjust)
        self._list.setMovement(QListView.Movement.Static)
        self._list.setIconSize(QSize(self.THUMB_W, self.THUMB_H))
        self._list.setGridSize(QSize(self.THUMB_W + 14, self.THUMB_H + 26))
        self._list.setSpacing(4)
        self._list.setFixedHeight(self.THUMB_H + 38)
        self._list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.itemClicked.connect(self._on_item_clicked)
        self._list.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self._list)

        self._apply_expanded_state()
        self._update_texts()

    @property
    def is_expanded(self) -> bool:
        return self._expanded

    @property
    def image_paths(self) -> list[Path]:
        """Return currently listed still image paths (newest first)."""
        return [it.path for it in self._items if not it.is_video]

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self._update_texts()

    def set_save_dir(self, save_dir: Path) -> None:
        self._save_dir = save_dir
        self.refresh()

    def set_expanded(self, expanded: bool) -> None:
        if self._expanded != expanded:
            self._expanded = expanded
            self._apply_expanded_state()
            self._update_texts()
            self.expanded_changed.emit(self._expanded)

    def toggle_expanded(self) -> None:
        self.set_expanded(not self._expanded)

    def _apply_expanded_state(self) -> None:
        self._list.setVisible(self._expanded and bool(self._items))
        self._empty_label.setVisible(self._expanded and not self._items)

    def _update_texts(self) -> None:
        arrow = "▼" if self._expanded else "▶"
        self._toggle_btn.setText(f"{arrow}  {tr(self._lang, 'gallery_title', count=len(self._items))}")
        self._empty_label.setText(tr(self._lang, "gallery_empty"))

    def refresh(self) -> None:
        if self._save_dir is None:
            return
        self._items = scan_media_files(self._save_dir)
        self._list.clear()

        live_keys = {(it.path, it.mtime) for it in self._items}
        # Prune stale cache entries
        self._thumb_cache = {k: v for k, v in self._thumb_cache.items() if k in live_keys}

        for it in self._items:
            cache_key = (it.path, it.mtime)
            icon = self._thumb_cache.get(cache_key)
            if icon is None:
                icon = QIcon(load_thumbnail(it.path, (self.THUMB_W, self.THUMB_H)))
                self._thumb_cache[cache_key] = icon

            label = it.path.stem
            if len(label) > 16:
                label = label[:15] + "…"
            item = QListWidgetItem(icon, label)
            item.setData(Qt.ItemDataRole.UserRole, str(it.path))
            size_kb = it.size_bytes / 1024.0
            item.setToolTip(f"{it.path.name} ({size_kb:.1f} KB)")
            self._list.addItem(item)

        self._apply_expanded_state()
        self._update_texts()

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        raw = item.data(Qt.ItemDataRole.UserRole)
        if raw:
            self.item_opened.emit(Path(str(raw)))

    def _on_context_menu(self, pos: QPoint) -> None:
        item = self._list.itemAt(pos)
        if item is None:
            return
        path = Path(str(item.data(Qt.ItemDataRole.UserRole)))
        is_video = path.suffix.lower() in VIDEO_EXTS

        menu = QMenu(self)
        open_act = menu.addAction(
            tr(self._lang, "gallery_play_video") if is_video else tr(self._lang, "viewer_title", name=path.name)
        )
        copy_act = None if is_video else menu.addAction(tr(self._lang, "gallery_copy_image"))
        reveal_act = menu.addAction(tr(self._lang, "gallery_open_explorer"))
        menu.addSeparator()
        del_act = menu.addAction(tr(self._lang, "gallery_delete"))

        chosen = menu.exec(self._list.mapToGlobal(pos))
        if chosen == open_act:
            self.item_opened.emit(path)
        elif copy_act is not None and chosen == copy_act:
            self.copy_requested.emit(path)
        elif chosen == reveal_act:
            self.reveal_requested.emit(path)
        elif chosen == del_act:
            self.delete_requested.emit(path)
