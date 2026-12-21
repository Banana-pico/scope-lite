"""Live video preview widget with digital zoom, drag pan, measurement, and annotations."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from scopelite.processing.overlay import (
    AnnotationItem,
    MeasurementLine,
    compute_scale_bar,
    effective_px_per_mm,
    format_distance,
)
from scopelite.processing.transform import apply_digital_zoom


class PreviewWidget(QWidget):
    """Displays live BGR frames with zoom, pan, scale bar, measurement, and annotations."""

    MODE_PAN = "pan"
    MODE_CALIBRATE = "calibrate"
    MODE_MEASURE = "measure"
    MODE_ARROW = "arrow"
    MODE_RECT = "rect"
    MODE_TEXT = "text"

    zoom_changed = Signal(float)
    calibration_measured = Signal(float)  # pixel length in unzoomed image space
    text_requested = Signal(float, float)  # normalized (nx, ny)
    overlays_changed = Signal()

    MIN_ZOOM = 1.0
    MAX_ZOOM = 8.0

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 360)
        self.setMouseTracking(True)

        self._qimage: QImage | None = None
        self._image_size: tuple[int, int] = (0, 0)  # (w, h)
        self._draw_rect: QRectF = QRectF()
        self._zoom: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0
        self._dragging: bool = False
        self._last_mouse_pos: QPointF | None = None

        # Interactive tool state
        self._mode: str = self.MODE_PAN
        self._active_color_bgr: tuple[int, int, int] = (68, 68, 239)  # Red in BGR
        self._draft_start: tuple[float, float] | None = None
        self._draft_end: tuple[float, float] | None = None

        # Overlays (normalized [0..1] image coordinates)
        self._measurements: list[MeasurementLine] = []
        self._annotations: list[AnnotationItem] = []
        self._px_per_mm: float = 0.0
        self._calib_base_width: int = 1280
        self._show_scale_bar: bool = False
        self._scale_bar_style: str = "bar"

        # Badges, toast, flash & placeholder
        self._placeholder_text: str = ""
        self._recording_badge: str = ""
        self._overlay_badge: str = ""
        self._flash_alpha: float = 0.0
        self._flash_timer = QTimer(self)
        self._flash_timer.setInterval(16)
        self._flash_timer.timeout.connect(self._step_flash)

        self._toast_text: str = ""
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._clear_toast)

    # ------------------------------------------------------------------
    # Properties & Overlay API
    # ------------------------------------------------------------------
    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def pan(self) -> tuple[float, float]:
        return (self._pan_x, self._pan_y)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def measurements(self) -> list[MeasurementLine]:
        return list(self._measurements)

    @property
    def annotations(self) -> list[AnnotationItem]:
        return list(self._annotations)

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self._draft_start = None
        self._draft_end = None
        if mode == self.MODE_PAN:
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if self._zoom > 1.0 else Qt.CursorShape.ArrowCursor
            )
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)
        self.update()

    def set_annotation_color(self, bgr: tuple[int, int, int]) -> None:
        self._active_color_bgr = bgr

    def set_calibration(
        self,
        px_per_mm: float,
        base_width: int,
        show_scale_bar: bool,
        scale_bar_style: str = "bar",
    ) -> None:
        self._px_per_mm = px_per_mm
        self._calib_base_width = max(160, base_width)
        self._show_scale_bar = show_scale_bar
        self._scale_bar_style = scale_bar_style
        self.update()

    def add_text_annotation(self, nx: float, ny: float, text: str) -> None:
        if not text.strip():
            return
        self._annotations.append(
            AnnotationItem(
                kind="text",
                x1=nx,
                y1=ny,
                color_bgr=self._active_color_bgr,
                text=text.strip(),
                thickness=2,
            )
        )
        self.overlays_changed.emit()
        self.update()

    def clear_measurements(self) -> None:
        self._measurements.clear()
        self.overlays_changed.emit()
        self.update()

    def undo_annotation(self) -> None:
        if self._annotations:
            self._annotations.pop()
            self.overlays_changed.emit()
            self.update()

    def clear_annotations(self) -> None:
        self._annotations.clear()
        self.overlays_changed.emit()
        self.update()

    # ------------------------------------------------------------------
    # Frame & Zoom Control
    # ------------------------------------------------------------------
    def set_frame(self, bgr_frame: np.ndarray) -> None:
        """Update the displayed frame from a BGR numpy array."""
        h, w = bgr_frame.shape[:2]
        self._image_size = (w, h)
        display_frame = (
            apply_digital_zoom(bgr_frame, self._zoom, self._pan_x, self._pan_y)
            if self._zoom > 1.0
            else bgr_frame
        )
        rgb = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
        dh, dw, ch = rgb.shape
        self._qimage = QImage(rgb.data, dw, dh, ch * dw, QImage.Format.Format_RGB888).copy()
        self.update()

    def clear_frame(self, message: str) -> None:
        self._qimage = None
        self._placeholder_text = message
        self.update()

    def set_recording_badge(self, text: str) -> None:
        if self._recording_badge != text:
            self._recording_badge = text
            self.update()

    def set_overlay_badge(self, text: str) -> None:
        if self._overlay_badge != text:
            self._overlay_badge = text
            self.update()

    def trigger_shutter_flash(self) -> None:
        """Play a brief (~160ms) white camera flash fade-out over the preview."""
        self._flash_alpha = 0.65
        if not self._flash_timer.isActive():
            self._flash_timer.start()
        self.update()

    def _step_flash(self) -> None:
        self._flash_alpha = max(0.0, self._flash_alpha - 0.075)
        if self._flash_alpha <= 0.0:
            self._flash_timer.stop()
        self.update()

    def show_toast(self, text: str, duration_ms: int = 2200) -> None:
        """Display a temporary status toast near the bottom-center of the preview."""
        self._toast_text = text
        self._toast_timer.start(duration_ms)
        self.update()

    def _clear_toast(self) -> None:
        self._toast_text = ""
        self.update()

    def set_zoom(self, zoom: float) -> None:
        clamped = max(self.MIN_ZOOM, min(self.MAX_ZOOM, round(zoom, 2)))
        if clamped <= 1.0:
            self._pan_x = 0.0
            self._pan_y = 0.0
        if clamped != self._zoom:
            self._zoom = clamped
            self.zoom_changed.emit(self._zoom)
            self.update()

    def zoom_in(self) -> None:
        step = 0.25 if self._zoom < 2.0 else 0.5
        self.set_zoom(self._zoom + step)

    def zoom_out(self) -> None:
        step = 0.25 if self._zoom <= 2.0 else 0.5
        self.set_zoom(self._zoom - step)

    def reset_zoom(self) -> None:
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.set_zoom(1.0)

    # ------------------------------------------------------------------
    # Coordinate Helpers
    # ------------------------------------------------------------------
    def _widget_to_norm(self, pos: QPointF) -> tuple[float, float] | None:
        if self._draw_rect.width() <= 0 or self._draw_rect.height() <= 0:
            return None
        nx = (pos.x() - self._draw_rect.x()) / self._draw_rect.width()
        ny = (pos.y() - self._draw_rect.y()) / self._draw_rect.height()
        return (max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny)))

    def _norm_to_widget(self, nx: float, ny: float) -> QPointF:
        return QPointF(
            self._draw_rect.x() + nx * self._draw_rect.width(),
            self._draw_rect.y() + ny * self._draw_rect.height(),
        )

    # ------------------------------------------------------------------
    # Mouse Events
    # ------------------------------------------------------------------
    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        if self._mode == self.MODE_PAN:
            if self._zoom > 1.0:
                self._dragging = True
                self._last_mouse_pos = event.position()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
            super().mousePressEvent(event)
            return

        norm = self._widget_to_norm(event.position())
        if norm is None:
            return

        if self._mode == self.MODE_TEXT:
            self.text_requested.emit(norm[0], norm[1])
            event.accept()
            return

        self._draft_start = norm
        self._draft_end = norm
        self.update()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._mode == self.MODE_PAN:
            if self._dragging and self._last_mouse_pos is not None and self._zoom > 1.0:
                diff = event.position() - self._last_mouse_pos
                self._last_mouse_pos = event.position()
                scale_x = max(1.0, self.width() / 2.0)
                scale_y = max(1.0, self.height() / 2.0)
                self._pan_x = max(-1.0, min(1.0, self._pan_x - (diff.x() / scale_x)))
                self._pan_y = max(-1.0, min(1.0, self._pan_y - (diff.y() / scale_y)))
                self.update()
                event.accept()
                return
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if self._zoom > 1.0 else Qt.CursorShape.ArrowCursor
            )
            super().mouseMoveEvent(event)
            return

        if self._draft_start is not None:
            norm = self._widget_to_norm(event.position())
            if norm is not None:
                self._draft_end = norm
                self.update()
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return

        if self._mode == self.MODE_PAN and self._dragging:
            self._dragging = False
            self._last_mouse_pos = None
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if self._zoom > 1.0 else Qt.CursorShape.ArrowCursor
            )
            event.accept()
            return

        if self._draft_start is not None and self._draft_end is not None:
            x1, y1 = self._draft_start
            x2, y2 = self._draft_end
            self._draft_start = None
            self._draft_end = None

            if math.hypot(x2 - x1, y2 - y1) >= 0.005:
                if self._mode == self.MODE_CALIBRATE:
                    img_w, img_h = self._image_size
                    if img_w > 0 and img_h > 0:
                        px_dist = math.hypot((x2 - x1) * img_w, (y2 - y1) * img_h) / self._zoom
                        self.calibration_measured.emit(px_dist)
                elif self._mode == self.MODE_MEASURE:
                    self._measurements.append(MeasurementLine(x1, y1, x2, y2))
                    self.overlays_changed.emit()
                elif self._mode in (self.MODE_ARROW, self.MODE_RECT):
                    self._annotations.append(
                        AnnotationItem(
                            kind=self._mode,
                            x1=x1,
                            y1=y1,
                            x2=x2,
                            y2=y2,
                            color_bgr=self._active_color_bgr,
                            thickness=2,
                        )
                    )
                    self.overlays_changed.emit()
            self.update()
            event.accept()
            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._mode == self.MODE_PAN:
            self.reset_zoom()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    @staticmethod
    def _bgr_to_qcolor(bgr: tuple[int, int, int]) -> QColor:
        return QColor(bgr[2], bgr[1], bgr[0])

    @staticmethod
    def _draw_arrow(painter: QPainter, p1: QPointF, p2: QPointF, color: QColor, width: int) -> None:
        painter.setPen(QPen(color, width))
        painter.drawLine(p1, p2)
        angle = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
        head_len = 13.0
        a1 = angle + math.pi * 0.82
        a2 = angle - math.pi * 0.82
        head = QPolygonF(
            [
                p2,
                QPointF(p2.x() + head_len * math.cos(a1), p2.y() + head_len * math.sin(a1)),
                QPointF(p2.x() + head_len * math.cos(a2), p2.y() + head_len * math.sin(a2)),
            ]
        )
        painter.setBrush(color)
        painter.drawPolygon(head)

    def _paint_overlays(self, painter: QPainter) -> None:
        img_w, img_h = self._image_size
        if img_w <= 0 or img_h <= 0 or self._draw_rect.isEmpty():
            return

        eff_ppm = effective_px_per_mm(
            self._px_per_mm, self._calib_base_width, img_w, zoom=self._zoom
        )

        # Saved annotations
        for item in self._annotations:
            color = self._bgr_to_qcolor(item.color_bgr)
            p1 = self._norm_to_widget(item.x1, item.y1)
            p2 = self._norm_to_widget(item.x2, item.y2)
            if item.kind == "arrow":
                self._draw_arrow(painter, p1, p2, color, item.thickness)
            elif item.kind == "rect":
                painter.setPen(QPen(color, item.thickness))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(p1, p2).normalized())
            elif item.kind == "text" and item.text:
                font = QFont()
                font.setPointSize(11)
                font.setBold(True)
                painter.setFont(font)
                painter.setPen(QColor("#000000"))
                painter.drawText(p1 + QPointF(1, 1), item.text)
                painter.setPen(color)
                painter.drawText(p1, item.text)

        # Saved measurements
        meas_color = QColor("#fde047")
        meas_font = QFont()
        meas_font.setPointSize(10)
        meas_font.setBold(True)
        painter.setFont(meas_font)
        for line in self._measurements:
            p1 = self._norm_to_widget(line.x1, line.y1)
            p2 = self._norm_to_widget(line.x2, line.y2)
            px_dist = math.hypot((line.x2 - line.x1) * img_w, (line.y2 - line.y1) * img_h)
            label = format_distance(px_dist, eff_ppm)
            painter.setPen(QPen(meas_color, 2))
            painter.drawLine(p1, p2)
            painter.setBrush(meas_color)
            painter.drawEllipse(p1, 3.5, 3.5)
            painter.drawEllipse(p2, 3.5, 3.5)
            mid = QPointF((p1.x() + p2.x()) / 2.0 + 6, (p1.y() + p2.y()) / 2.0 - 6)
            painter.setPen(QColor("#000000"))
            painter.drawText(mid + QPointF(1, 1), label)
            painter.setPen(meas_color)
            painter.drawText(mid, label)

        # Live rubberband draft
        if self._draft_start is not None and self._draft_end is not None:
            p1 = self._norm_to_widget(*self._draft_start)
            p2 = self._norm_to_widget(*self._draft_end)
            if self._mode in (self.MODE_CALIBRATE, self.MODE_MEASURE):
                c = QColor("#38bdf8") if self._mode == self.MODE_CALIBRATE else meas_color
                painter.setPen(QPen(c, 2, Qt.PenStyle.DashLine))
                painter.drawLine(p1, p2)
                px_dist = math.hypot(
                    (self._draft_end[0] - self._draft_start[0]) * img_w,
                    (self._draft_end[1] - self._draft_start[1]) * img_h,
                )
                label = (
                    f"{px_dist / self._zoom:.1f} px"
                    if self._mode == self.MODE_CALIBRATE
                    else format_distance(px_dist, eff_ppm)
                )
                painter.setPen(c)
                painter.drawText(p2 + QPointF(8, -8), label)
            elif self._mode == self.MODE_ARROW:
                self._draw_arrow(painter, p1, p2, self._bgr_to_qcolor(self._active_color_bgr), 2)
            elif self._mode == self.MODE_RECT:
                painter.setPen(
                    QPen(self._bgr_to_qcolor(self._active_color_bgr), 2, Qt.PenStyle.DashLine)
                )
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(p1, p2).normalized())

        # Scale bar / ruler / crosshair / grid
        if self._show_scale_bar:
            bar_info = compute_scale_bar(img_w, eff_ppm)
            if bar_info is not None:
                bar_px_img, label = bar_info
                scale_ratio = self._draw_rect.width() / float(img_w)
                bar_w = bar_px_img * scale_ratio

                if self._scale_bar_style == "grid":
                    step = max(18.0, bar_w / 2.0 if bar_w >= 80.0 else bar_w)
                    painter.setPen(QPen(QColor(226, 232, 240, 85), 1))
                    cx = self._draw_rect.center().x()
                    cy = self._draw_rect.center().y()
                    gx = cx
                    while gx >= self._draw_rect.left():
                        painter.drawLine(
                            QPointF(gx, self._draw_rect.top()),
                            QPointF(gx, self._draw_rect.bottom()),
                        )
                        gx -= step
                    gx = cx + step
                    while gx <= self._draw_rect.right():
                        painter.drawLine(
                            QPointF(gx, self._draw_rect.top()),
                            QPointF(gx, self._draw_rect.bottom()),
                        )
                        gx += step
                    gy = cy
                    while gy >= self._draw_rect.top():
                        painter.drawLine(
                            QPointF(self._draw_rect.left(), gy),
                            QPointF(self._draw_rect.right(), gy),
                        )
                        gy -= step
                    gy = cy + step
                    while gy <= self._draw_rect.bottom():
                        painter.drawLine(
                            QPointF(self._draw_rect.left(), gy),
                            QPointF(self._draw_rect.right(), gy),
                        )
                        gy += step
                elif self._scale_bar_style == "crosshair":
                    cx = self._draw_rect.center().x()
                    cy = self._draw_rect.center().y()
                    painter.setPen(QPen(QColor(224, 242, 254, 175), 1))
                    painter.drawLine(
                        QPointF(self._draw_rect.left(), cy),
                        QPointF(self._draw_rect.right(), cy),
                    )
                    painter.drawLine(
                        QPointF(cx, self._draw_rect.top()),
                        QPointF(cx, self._draw_rect.bottom()),
                    )
                    tick_step = max(10.0, bar_w / 4.0)
                    for k in range(-25, 26):
                        if k == 0:
                            continue
                        tlen = 7.0 if k % 4 == 0 else 3.5
                        tx = cx + k * tick_step
                        if self._draw_rect.left() <= tx <= self._draw_rect.right():
                            painter.drawLine(QPointF(tx, cy - tlen), QPointF(tx, cy + tlen))
                        ty = cy + k * tick_step
                        if self._draw_rect.top() <= ty <= self._draw_rect.bottom():
                            painter.drawLine(QPointF(cx - tlen, ty), QPointF(cx + tlen, ty))

                margin = 18.0
                x2 = self._draw_rect.right() - margin
                x1 = x2 - bar_w
                y = self._draw_rect.bottom() - margin
                box = QRectF(x1 - 10, y - 28, bar_w + 20, 38)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(15, 23, 42, 200))
                painter.drawRoundedRect(box, 5, 5)
                painter.setPen(QPen(QColor("#ffffff"), 2.5))
                painter.drawLine(QPointF(x1, y), QPointF(x2, y))
                painter.drawLine(QPointF(x1, y - 5), QPointF(x1, y + 5))
                painter.drawLine(QPointF(x2, y - 5), QPointF(x2, y + 5))
                if self._scale_bar_style == "ruler":
                    painter.setPen(QPen(QColor("#ffffff"), 1.3))
                    for sub in range(1, 5):
                        sx = x1 + bar_w * (sub / 5.0)
                        painter.drawLine(QPointF(sx, y - 4), QPointF(sx, y + 2))
                sb_font = QFont()
                sb_font.setPointSize(9)
                sb_font.setBold(True)
                painter.setFont(sb_font)
                painter.drawText(
                    QRectF(x1 - 4, y - 24, bar_w + 8, 18), Qt.AlignmentFlag.AlignCenter, label
                )

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#070a12"))

        if self._qimage is not None and not self._qimage.isNull():
            img_w = self._qimage.width()
            img_h = self._qimage.height()
            widget_w = self.width()
            widget_h = self.height()
            scale = min(widget_w / img_w, widget_h / img_h)
            draw_w = img_w * scale
            draw_h = img_h * scale
            x = (widget_w - draw_w) / 2.0
            y = (widget_h - draw_h) / 2.0
            self._draw_rect = QRectF(x, y, draw_w, draw_h)
            painter.drawImage(self._draw_rect, self._qimage)
            self._paint_overlays(painter)
        else:
            self._draw_rect = QRectF()
            painter.setPen(QColor("#94a3b8"))
            font = QFont()
            font.setPointSize(11)
            painter.setFont(font)
            painter.drawText(
                self.rect().adjusted(28, 28, -28, -28),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._placeholder_text,
            )

        # Top-left recording / timelapse badge
        if self._recording_badge:
            badge_font = QFont()
            badge_font.setPointSize(10)
            badge_font.setBold(True)
            painter.setFont(badge_font)
            fm = QFontMetrics(badge_font)
            text_w = fm.horizontalAdvance(self._recording_badge)
            badge_rect = QRectF(14, 14, text_w + 26, 30)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(220, 38, 38, 225))
            painter.drawRoundedRect(badge_rect, 6, 6)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self._recording_badge)

        # Top-right transform pill badge
        if self._overlay_badge and self._qimage is not None:
            pill_font = QFont()
            pill_font.setPointSize(9)
            pill_font.setBold(True)
            painter.setFont(pill_font)
            fm = QFontMetrics(pill_font)
            text_w = fm.horizontalAdvance(self._overlay_badge)
            pill_w = text_w + 28
            pill_h = 28
            pill_rect = QRectF(self.width() - pill_w - 14, 14, pill_w, pill_h)
            painter.setPen(QPen(QColor("#334155"), 1))
            painter.setBrush(QColor(15, 23, 42, 210))
            painter.drawRoundedRect(pill_rect, 6, 6)
            painter.setPen(QColor("#e2e8f0"))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, self._overlay_badge)

        # Shutter flash overlay
        if self._flash_alpha > 0.0:
            target = self._draw_rect if not self._draw_rect.isEmpty() else QRectF(self.rect())
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, round(255 * self._flash_alpha)))
            painter.drawRect(target)

        # Bottom-center toast pill
        if self._toast_text:
            toast_font = QFont()
            toast_font.setPointSize(10)
            toast_font.setBold(True)
            painter.setFont(toast_font)
            fm = QFontMetrics(toast_font)
            tw = fm.horizontalAdvance(self._toast_text) + 34
            th = 32
            tx = (self.width() - tw) / 2.0
            ty = self.height() - th - 16
            toast_rect = QRectF(tx, ty, tw, th)
            painter.setPen(QPen(QColor("#22c55e"), 1.2))
            painter.setBrush(QColor(15, 23, 42, 225))
            painter.drawRoundedRect(toast_rect, 16, 16)
            painter.setPen(QColor("#f8fafc"))
            painter.drawText(toast_rect, Qt.AlignmentFlag.AlignCenter, self._toast_text)

        painter.end()
