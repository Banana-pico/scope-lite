"""Generate crisp ScopeLite app icons (PNG and multi-resolution Windows ICO)."""

from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication


def render_icon(size: int) -> QImage:
    """Render the ScopeLite microscope lens icon at the given square pixel size."""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = float(size)

    # 1. Rounded dark-navy squircle background
    margin = s * 0.05
    bg_rect = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
    bg_grad = QLinearGradient(0, 0, s, s)
    bg_grad.setColorAt(0.0, QColor("#172554"))
    bg_grad.setColorAt(0.55, QColor("#0f172a"))
    bg_grad.setColorAt(1.0, QColor("#070a12"))
    painter.setPen(QPen(QColor("#334155"), max(1.0, s * 0.02)))
    painter.setBrush(bg_grad)
    painter.drawRoundedRect(bg_rect, s * 0.22, s * 0.22)

    center = QPointF(s * 0.5, s * 0.5)

    # 2. Outer metallic/blue optical ring
    outer_r = s * 0.33
    ring_grad = QConicalGradient(center, 45)
    ring_grad.setColorAt(0.0, QColor("#38bdf8"))
    ring_grad.setColorAt(0.35, QColor("#2563eb"))
    ring_grad.setColorAt(0.7, QColor("#1d4ed8"))
    ring_grad.setColorAt(1.0, QColor("#38bdf8"))
    painter.setPen(QPen(ring_grad, max(1.5, s * 0.065)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, outer_r, outer_r)

    # 3. Inner glass lens interior
    inner_r = s * 0.255
    lens_grad = QRadialGradient(QPointF(s * 0.43, s * 0.42), inner_r * 1.2)
    lens_grad.setColorAt(0.0, QColor("#38bdf8"))
    lens_grad.setColorAt(0.35, QColor("#1d4ed8"))
    lens_grad.setColorAt(0.85, QColor("#0f172a"))
    lens_grad.setColorAt(1.0, QColor("#020617"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(lens_grad)
    painter.drawEllipse(center, inner_r, inner_r)

    # 4. Precision reticle / crosshair ticks inside the lens
    tick_pen = QPen(QColor(224, 242, 254, 210), max(1.0, s * 0.018), Qt.PenStyle.SolidLine)
    tick_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(tick_pen)
    gap = s * 0.065
    arm = s * 0.175
    painter.drawLine(QPointF(center.x() - arm, center.y()), QPointF(center.x() - gap, center.y()))
    painter.drawLine(QPointF(center.x() + gap, center.y()), QPointF(center.x() + arm, center.y()))
    painter.drawLine(QPointF(center.x(), center.y() - arm), QPointF(center.x(), center.y() - gap))
    painter.drawLine(QPointF(center.x(), center.y() + gap), QPointF(center.x(), center.y() + arm))

    # Center glowing focus dot
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#7dd3fc"))
    dot_r = max(1.2, s * 0.026)
    painter.drawEllipse(center, dot_r, dot_r)

    # 5. Subtle glass specular highlight (top-left)
    hl_r = s * 0.055
    painter.setBrush(QColor(255, 255, 255, 165))
    painter.drawEllipse(QPointF(s * 0.38, s * 0.36), hl_r, hl_r * 0.65)

    painter.end()
    return img


def qimage_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def write_ico(path: Path, sizes: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)) -> None:
    """Pack multiple PNG-encoded icon sizes into a standard Windows .ico file."""
    entries: list[tuple[int, bytes]] = []
    for sz in sizes:
        entries.append((sz, qimage_to_png_bytes(render_icon(sz))))

    header = struct.pack("<HHH", 0, 1, len(entries))
    directory = bytearray()
    payload = bytearray()
    offset = 6 + 16 * len(entries)

    for sz, png_bytes in entries:
        dim = 0 if sz >= 256 else sz
        directory.extend(
            struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_bytes), offset)
        )
        payload.extend(png_bytes)
        offset += len(png_bytes)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + bytes(directory) + bytes(payload))


def main() -> None:
    app = QApplication.instance() or QApplication([])
    assets_dir = Path(__file__).resolve().parents[1] / "src" / "scopelite" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    png_256 = render_icon(256)
    png_256.save(str(assets_dir / "scopelite.png"), "PNG")
    write_ico(assets_dir / "scopelite.ico")
    print(f"Generated icons in {assets_dir}")
    _ = app


if __name__ == "__main__":
    main()
